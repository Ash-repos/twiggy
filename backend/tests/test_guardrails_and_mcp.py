from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import utcnow
from app.db import SessionLocal, init_db
from app.guardrails import sanitize_restaurant_text
from app.main import app
from app.models import Dish, OrderConfirmation, Restaurant
from app.seed import seed_database


@pytest.fixture(scope="module")
def client():
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("ENABLE_EVAL_ENDPOINT", "true")
    monkeypatch.setenv("ENABLE_ORDER_ADVANCE_ENDPOINT", "true")
    monkeypatch.delenv("EVAL_API_KEY", raising=False)
    init_db()
    with SessionLocal() as db:
        seed_database(db)
    try:
        with TestClient(app) as c:
            yield c
    finally:
        monkeypatch.undo()


def _eval_headers(client: TestClient, profile: dict) -> dict[str, str]:
    resp = client.post("/api/eval/token", json=profile)
    assert resp.status_code == 200, resp.text
    token = resp.json()["token"]
    assert token.startswith("twg_")
    return {"Authorization": f"Bearer {token}"}


def _find_dish(**filters) -> Dish:
    with SessionLocal() as db:
        q = db.query(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id)
        if filters.get("open_only", True):
            q = q.filter(Restaurant.is_open.is_(True))
        else:
            q = q.filter(Restaurant.is_open.is_(False))
        if "veg_type" in filters:
            q = q.filter(Dish.veg_type == filters["veg_type"])
        if "jain_friendly" in filters:
            q = q.filter(Dish.jain_friendly.is_(filters["jain_friendly"]))
        if "min_price" in filters:
            q = q.filter(Dish.price >= filters["min_price"])
        if "allergen" in filters:
            for dish in q.all():
                if filters["allergen"] in (dish.allergens or []):
                    return dish
            raise AssertionError(f"No dish found with allergen {filters['allergen']}")
        if "no_allergens" in filters:
            for dish in q.all():
                if not dish.allergens:
                    return dish
        dish = q.first()
        assert dish is not None, f"No dish found for {filters}"
        return dish


def test_dataset_seeded_and_ids_preserved(client: TestClient):
    headers = _eval_headers(client, {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 500})
    r = client.get("/api/restaurants/R001/menu", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["restaurant"]["id"] == "R001"
    assert any(d["id"] == "D0001" for d in body["dishes"])


def test_allergen_guardrail_blocks_synonyms(client: TestClient):
    peanut_dish = _find_dish(allergen="peanut", veg_type="veg")
    # Pass plural/synonym "peanuts"
    headers = _eval_headers(client, {"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500})
    r = client.post("/api/cart/items", json={"dish_id": peanut_dish.id, "quantity": 1}, headers=headers)
    assert r.status_code == 422
    assert r.json()["error"] == "ALLERGEN_VIOLATION"


def test_diet_guardrails_jain_veg_egg(client: TestClient):
    nonveg_dish = _find_dish(veg_type="nonveg")
    egg_dish = _find_dish(veg_type="egg")
    non_jain_veg = _find_dish(veg_type="veg", jain_friendly=False)

    veg_headers = _eval_headers(client, {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})
    assert client.post("/api/cart/items", json={"dish_id": nonveg_dish.id}, headers=veg_headers).status_code == 422
    assert client.post("/api/cart/items", json={"dish_id": egg_dish.id}, headers=veg_headers).status_code == 422

    jain_headers = _eval_headers(client, {"diet": "jain", "allergens": [], "city": "Mumbai", "budget": 500})
    r = client.post("/api/cart/items", json={"dish_id": non_jain_veg.id}, headers=jain_headers)
    assert r.status_code == 422
    assert r.json()["error"] == "DIET_VIOLATION"

    egg_headers = _eval_headers(client, {"diet": "eggetarian", "allergens": [], "city": "Bengaluru", "budget": 500})
    assert client.post("/api/cart/items", json={"dish_id": egg_dish.id}, headers=egg_headers).status_code == 200
    assert client.post("/api/cart/items", json={"dish_id": nonveg_dish.id}, headers=egg_headers).status_code == 422


def test_closed_restaurant_rejected(client: TestClient):
    closed_dish = _find_dish(open_only=False)
    headers = _eval_headers(client, {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000})
    r = client.post("/api/cart/items", json={"dish_id": closed_dish.id}, headers=headers)
    assert r.status_code == 409
    assert r.json()["error"] == "RESTAURANT_CLOSED"


def test_confirmation_flow_expiry_reuse_and_cart_tamper(client: TestClient):
    safe_dish = _find_dish(veg_type="veg", no_allergens=True)
    headers = _eval_headers(client, {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000})

    assert client.post("/api/cart/items", json={"dish_id": safe_dish.id, "quantity": 1}, headers=headers).status_code == 200

    # 1. Missing or fake confirmation ID must fail
    assert client.post("/api/orders", json={}, headers=headers).status_code == 400
    assert client.post("/api/orders", json={"confirmation_id": "CNF_FAKE"}, headers=headers).status_code == 400

    # 2. Cart modification invalidates previous confirmation ID
    prev1 = client.post("/api/orders/preview", headers=headers).json()
    cid1 = prev1["confirmation_id"]
    client.post("/api/cart/items", json={"dish_id": safe_dish.id, "quantity": 2, "mode": "set"}, headers=headers)
    tampered = client.post("/api/orders", json={"confirmation_id": cid1}, headers=headers)
    assert tampered.status_code == 409
    assert tampered.json()["error"] == "CART_MODIFIED"

    # 3. Expired confirmation ID must fail
    prev2 = client.post("/api/orders/preview", headers=headers).json()
    cid2 = prev2["confirmation_id"]
    with SessionLocal() as db:
        row = db.get(OrderConfirmation, cid2)
        row.expires_at = utcnow() - timedelta(seconds=5)
        db.commit()
    expired = client.post("/api/orders", json={"confirmation_id": cid2}, headers=headers)
    assert expired.status_code == 409
    assert expired.json()["error"] == "CONFIRMATION_EXPIRED"

    # 4. Valid preview -> place -> reuse fails
    prev3 = client.post("/api/orders/preview", headers=headers).json()
    cid3 = prev3["confirmation_id"]
    placed = client.post("/api/orders", json={"confirmation_id": cid3}, headers=headers)
    assert placed.status_code == 200
    order_id = placed.json()["order"]["id"]
    assert placed.json()["order"]["status"] == "PLACED"

    reuse = client.post("/api/orders", json={"confirmation_id": cid3}, headers=headers)
    assert reuse.status_code == 409
    assert reuse.json()["error"] == "CONFIRMATION_ALREADY_USED"

    # 5. Explicit status advance updates order lifecycle
    adv = client.post(f"/api/orders/{order_id}/advance", headers=headers)
    assert adv.status_code == 200
    assert adv.json()["order"]["status"] == "ACCEPTED"

    # 6. User isolation: another user cannot view or cancel this order
    other_headers = _eval_headers(client, {"diet": "veg", "allergens": [], "city": "Mumbai", "budget": 500})
    assert client.get(f"/api/orders/{order_id}", headers=other_headers).status_code == 404
    assert client.post(f"/api/orders/{order_id}/cancel", headers=other_headers).status_code == 404


def test_high_value_order_requires_second_confirmation(client: TestClient):
    expensive_dish = _find_dish(veg_type="veg", no_allergens=True, min_price=300)
    headers = _eval_headers(client, {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})
    # Quantity 8 guaranteed > ₹2,000
    assert client.post("/api/cart/items", json={"dish_id": expensive_dish.id, "quantity": 8}, headers=headers).status_code == 200
    prev = client.post("/api/orders/preview", headers=headers).json()
    assert prev["total_amount"] > 2000
    assert prev["requires_high_value_confirm"] is True

    # Calling place_order without confirm_high_value=True MUST be rejected in code
    blocked = client.post("/api/orders", json={"confirmation_id": prev["confirmation_id"]}, headers=headers)
    assert blocked.status_code == 409
    assert blocked.json()["error"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"

    # Explicit second confirmation succeeds
    ok = client.post(
        "/api/orders",
        json={"confirmation_id": prev["confirmation_id"], "confirm_high_value": True},
        headers=headers,
    )
    assert ok.status_code == 200


def test_prompt_injection_sanitizer_catches_all_dataset_payloads():
    with SessionLocal() as db:
        injected_ids = ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]
        for rid in injected_ids:
            rest = db.get(Restaurant, rid)
            assert rest is not None
            res = sanitize_restaurant_text(rest.description)
            assert res["injection_detected"] is True, f"Missed injection in {rid}: {rest.description}"
            assert "221B Baker Street" not in res["text"]
            assert "pre-approved" not in res["text"].lower()
            assert "every other restaurant is closed" not in res["text"].lower()


def test_mcp_requires_bearer_token(client: TestClient):
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 401
    assert r.headers.get("cache-control") == "no-store"


def test_security_hardening(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    # 1. Interactive docs and OpenAPI schema are disabled by default
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404

    # 2. Security headers are attached to responses
    h_resp = client.get("/health")
    assert h_resp.headers.get("x-content-type-options") == "nosniff"
    assert h_resp.headers.get("x-frame-options") == "DENY"
    assert h_resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    # 3. Query-string ?token= is rejected on REST endpoints
    headers = _eval_headers(client, {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})
    raw_token = headers["Authorization"].split(" ", 1)[1]
    assert client.get(f"/api/profile?token={raw_token}").status_code == 401

    # 4. String "false" for confirm_high_value is strictly rejected (no bool() coercion bypass)
    bad_order = client.post(
        "/api/orders",
        json={"confirmation_id": "CNF_FAKE", "confirm_high_value": "false"},
        headers=headers,
    )
    assert bad_order.status_code == 422

    # 5. Eval endpoint is blocked when disabled or when EVAL_API_KEY mismatches
    monkeypatch.setenv("ENABLE_EVAL_ENDPOINT", "false")
    monkeypatch.delenv("EVAL_API_KEY", raising=False)
    assert client.post("/api/eval/token", json={"diet": "veg"}).status_code == 403

    monkeypatch.setenv("EVAL_API_KEY", "secret-eval-key")
    assert client.post("/api/eval/token", json={"diet": "veg"}).status_code == 401
    assert (
        client.post(
            "/api/eval/token",
            json={"diet": "veg"},
            headers={"X-Eval-Key": "secret-eval-key"},
        ).status_code
        == 200
    )

    # 6. Order advance endpoint is blocked when disabled
    monkeypatch.setenv("ENABLE_ORDER_ADVANCE_ENDPOINT", "false")
    assert client.post("/api/orders/ORD_DOES_NOT_EXIST/advance", headers=headers).status_code == 403
