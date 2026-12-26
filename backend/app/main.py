import asyncio
import hmac
import logging
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session
from starlette.responses import Response

from app import commerce
from app.agent import run_genie_turn_stream
from app.auth import (
    create_user_record,
    extract_bearer_token,
    get_current_user,
    issue_token,
    revoke_token,
    verify_password,
)
from app.config import get_city_coords, settings
from app.db import SessionLocal, get_db, init_db, ping_db
from app.events import broker, format_sse
from app.guardrails import GuardrailError, normalize_allergen_list, normalize_diet
from app.mcp_server import create_mcp_asgi_app, mcp
from app.models import ChatMessage, Restaurant, User
from app.schemas import (
    AddToCartRequest,
    AuthResponse,
    ChatRequest,
    EvalTokenRequest,
    LoginRequest,
    PlaceOrderRequest,
    ProfileUpdateRequest,
    SignupRequest,
    UserProfileResponse,
)
from app.security import (
    chat_limiter,
    eval_token_limiter,
    get_client_ip,
    login_limiter,
    signup_limiter,
)
from app.seed import seed_database

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("twiggy.api")


def _serialize_user(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        address=user.address,
        city=user.city,
        lat=user.lat,
        lng=user.lng,
        diet=user.diet,
        allergens=user.allergens or [],
        default_budget=user.default_budget,
    )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_startup()
    init_db()
    with SessionLocal() as db:
        if db.query(Restaurant).count() == 0:
            stats = seed_database(db)
            logger.info("Seeded Supabase database on startup: %s", stats)

    async with mcp.session_manager.run():
        yield


_docs_enabled = settings.api_docs_enabled

app = FastAPI(
    title="Twiggy Commerce + MCP + Genie API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if _docs_enabled else None,
    redoc_url="/redoc" if _docs_enabled else None,
    openapi_url="/openapi.json" if _docs_enabled else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Eval-Key", "Mcp-Session-Id"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.url.path.startswith(("/api/auth/", "/api/eval/")):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(GuardrailError)
async def guardrail_exception_handler(_request: Request, exc: GuardrailError):
    code_to_status = {
        "RESTAURANT_NOT_FOUND": 404,
        "DISH_NOT_FOUND": 404,
        "ORDER_NOT_FOUND": 404,
        "UNAUTHORIZED": 401,
        "CONFIRMATION_REQUIRED": 400,
        "INVALID_CONFIRMATION": 400,
        "CONFIRMATION_EXPIRED": 409,
        "CONFIRMATION_ALREADY_USED": 409,
        "CART_MODIFIED": 409,
        "HIGH_VALUE_CONFIRMATION_REQUIRED": 409,
        "RESTAURANT_CLOSED": 409,
        "ALLERGEN_VIOLATION": 422,
        "DIET_VIOLATION": 422,
        "DIFFERENT_RESTAURANT": 409,
        "EMPTY_CART": 400,
        "ORDER_NOT_CANCELLABLE": 409,
        "ORDER_TERMINAL": 409,
    }
    return JSONResponse(status_code=code_to_status.get(exc.code, 400), content=exc.to_dict())


@app.get("/health")
def health_check(request: Request, db: Session = Depends(get_db)):
    if not ping_db():
        raise HTTPException(status_code=503, detail="Database unreachable")
    mcp_url = (
        settings.canonical_mcp_url
        if settings.resolved_backend_base_url
        else f"{str(request.base_url).rstrip('/')}/mcp"
    )
    return {
        "status": "ok",
        "database_backend": "postgresql",
        "restaurants": db.query(Restaurant).count(),
        "gemini_configured": bool(settings.resolved_gemini_api_key),
        "mcp_endpoint": "/mcp",
        "mcp_url": mcp_url,
    }


# ---------- Auth & Eval Token Contract ----------

@app.post("/api/eval/token")
def create_eval_token(payload: EvalTokenRequest, request: Request, db: Session = Depends(get_db)):
    """Provision an isolated eval user/token. Disabled by default in production unless gated."""
    eval_token_limiter.enforce(f"eval:{get_client_ip(request)}")
    expected_key = settings.resolved_eval_api_key
    if expected_key:
        provided_key = request.headers.get("X-Eval-Key", "").strip()
        if not provided_key or not hmac.compare_digest(provided_key, expected_key):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing X-Eval-Key.")
    elif not settings.eval_endpoint_enabled:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Eval token endpoint is disabled.")

    city = payload.city.strip().title()
    user = create_user_record(
        db,
        email=f"eval_{uuid.uuid4().hex[:12]}@twiggy.eval",
        password=uuid.uuid4().hex,
        name="Eval User",
        city=city,
        address=payload.address or f"MG Road, {city}",
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.budget,
        is_eval_user=True,
    )
    token = issue_token(db, user.id, label="eval")
    return {"token": token}


@app.post("/api/auth/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, request: Request, db: Session = Depends(get_db)):
    signup_limiter.enforce(f"signup:{get_client_ip(request)}")
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = create_user_record(
        db,
        email=email,
        password=payload.password,
        name=payload.name,
        address=payload.address,
        city=payload.city,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.default_budget,
    )
    token = issue_token(db, user.id, label="web")
    return AuthResponse(token=token, user=_serialize_user(user))


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    login_limiter.enforce(f"login:{get_client_ip(request)}")
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = issue_token(db, user.id, label="web")
    return AuthResponse(token=token, user=_serialize_user(user))


@app.post("/api/auth/logout")
def logout(request: Request, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    token = extract_bearer_token(request.headers.get("Authorization"))
    revoke_token(db, token)
    return {"ok": True}


@app.get("/api/profile", response_model=UserProfileResponse)
def get_profile(user: User = Depends(get_current_user)):
    return _serialize_user(user)


@app.patch("/api/profile", response_model=UserProfileResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.address is not None:
        user.address = payload.address.strip()
    if payload.city is not None:
        user.city = payload.city.strip().title()
        if payload.lat is None or payload.lng is None:
            lat, lng = get_city_coords(user.city)
            user.lat, user.lng = lat, lng
    if payload.lat is not None:
        user.lat = payload.lat
    if payload.lng is not None:
        user.lng = payload.lng
    if payload.diet is not None:
        user.diet = normalize_diet(payload.diet)
    if payload.allergens is not None:
        user.allergens = normalize_allergen_list(payload.allergens)
    if payload.default_budget is not None:
        user.default_budget = payload.default_budget
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@app.get("/api/preferences")
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.get_user_preferences(db, user)


# ---------- Commerce REST API ----------

@app.get("/api/restaurants")
def api_search_restaurants(
    query: str | None = None,
    cuisine: str | None = None,
    city: str | None = None,
    max_price: int | None = Query(default=None, ge=1),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    min_spice: int | None = Query(default=None, ge=1, le=5),
    max_spice: int | None = Query(default=None, ge=1, le=5),
    veg_only: bool | None = None,
    open_only: bool = True,
    limit: int = Query(default=15, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.search_restaurants(
        db,
        user,
        query=query,
        cuisine=cuisine,
        city=city,
        max_price=max_price,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        min_spice=min_spice,
        max_spice=max_spice,
        veg_only=veg_only,
        open_only=open_only,
        limit=limit,
    )


@app.get("/api/restaurants/{restaurant_id}/menu")
def api_get_menu(
    restaurant_id: str,
    include_incompatible: bool = False,
    query: str | None = None,
    max_price: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_eta_minutes: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.get_menu(
        db,
        user,
        restaurant_id,
        include_incompatible=include_incompatible,
        query=query,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        max_eta_minutes=max_eta_minutes,
    )


@app.get("/api/cart")
def api_view_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.view_cart(db, user)


@app.post("/api/cart/items")
def api_add_to_cart(
    payload: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.add_to_cart(db, user, payload.dish_id, payload.quantity, payload.mode)


@app.delete("/api/cart")
def api_clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.clear_cart(db, user)


@app.post("/api/orders/preview")
def api_preview_order(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.preview_order(db, user)


@app.post("/api/orders")
def api_place_order(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce.place_order(
        db,
        user,
        confirmation_id=payload.confirmation_id,
        confirm_high_value=payload.confirm_high_value,
    )


@app.get("/api/orders")
def api_list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"orders": commerce.list_orders(db, user)}


@app.get("/api/orders/{order_id}")
def api_track_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.track_order(db, user, order_id)


@app.post("/api/orders/{order_id}/cancel")
def api_cancel_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.cancel_order(db, user, order_id)


@app.post("/api/orders/{order_id}/advance")
def api_advance_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not settings.order_advance_enabled:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Order advance endpoint is disabled.")
    return commerce.advance_order_status(db, user, order_id)


@app.get("/api/orders/stream/live")
async def api_orders_live_stream(request: Request, user: User = Depends(get_current_user)):
    queue = broker.subscribe_user(user.id)

    async def event_gen() -> AsyncGenerator[str, None]:
        try:
            with SessionLocal() as db:
                current = commerce.list_orders(db, user)
            yield format_sse("orders_snapshot", {"orders": current})
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                    yield format_sse(event["type"], event)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            broker.unsubscribe_user(user.id, queue)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@app.get("/api/orders/{order_id}/stream")
async def api_single_order_stream(order_id: str, request: Request, user: User = Depends(get_current_user)):
    with SessionLocal() as db:
        initial = commerce.track_order(db, user, order_id)
    queue = broker.subscribe_order(initial["order"]["id"])

    async def event_gen() -> AsyncGenerator[str, None]:
        try:
            yield format_sse("order_status", {"order": initial["order"]})
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                    yield format_sse("order_status", event)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            broker.unsubscribe_order(initial["order"]["id"], queue)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


# ---------- Genie Agent Chat & History ----------

@app.get("/api/chat/history")
def api_chat_history(
    session_id: str = "default",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id, ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return {
        "messages": [
            {
                "id": r.id,
                "role": r.role,
                "content": r.content,
                "tool_trace": r.tool_trace or [],
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@app.delete("/api/chat/history")
def api_clear_chat_history(
    session_id: str = "default",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(ChatMessage).filter(ChatMessage.user_id == user.id, ChatMessage.session_id == session_id).delete()
    db.commit()
    return {"ok": True}


@app.post("/api/chat/stream")
async def api_chat_stream(
    payload: ChatRequest,
    request: Request,
    user: User = Depends(get_current_user),
):
    chat_limiter.enforce(f"chat:{user.id}")
    bearer_token = extract_bearer_token(request.headers.get("Authorization")) or ""
    asgi_app = request.app

    async def event_gen() -> AsyncGenerator[str, None]:
        with SessionLocal() as db:
            db_user = db.get(User, user.id)
            async for evt in run_genie_turn_stream(
                db=db,
                user=db_user,
                bearer_token=bearer_token,
                user_message=payload.message,
                session_id=payload.session_id,
                asgi_app=asgi_app,
            ):
                yield format_sse(evt["event"], evt["data"])

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------- Mount Remote Streamable HTTP MCP Server at /mcp ----------
_mcp_app = create_mcp_asgi_app()


# Match exact /mcp BEFORE Mount("/mcp") so POST /mcp never gets a 307 redirect in strict MCP clients
@app.api_route("/mcp", methods=["GET", "POST", "DELETE", "OPTIONS"], include_in_schema=False)
async def mcp_root_passthrough(request: Request):
    return await _asgi_call_mcp(request)


async def _asgi_call_mcp(request: Request):
    status_code = 200
    headers: list[tuple[bytes, bytes]] = []
    body_chunks: list[bytes] = []

    async def send(message):
        nonlocal status_code, headers
        if message["type"] == "http.response.start":
            status_code = message["status"]
            headers = message.get("headers", [])
        elif message["type"] == "http.response.body":
            body_chunks.append(message.get("body", b""))

    scope = dict(request.scope)
    scope["path"] = "/"
    scope["root_path"] = ""
    await _mcp_app(scope, request.receive, send)
    resp = Response(content=b"".join(body_chunks), status_code=status_code)
    # Preserve multi-value headers instead of collapsing into a dict
    for k, v in headers:
        key = k.decode("latin-1")
        if key.lower() == "content-length":
            continue
        resp.headers.append(key, v.decode("latin-1"))
    return resp


app.mount("/mcp", _mcp_app)
