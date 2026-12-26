import hashlib
import json
import math
import re
from typing import Any

# Canonical diet hierarchy mapping user diet -> allowed dish veg_type values
VALID_DIETS = {"veg", "jain", "eggetarian", "nonveg"}

DIET_ALIASES = {
    "veg": "veg",
    "vegetarian": "veg",
    "pure veg": "veg",
    "jain": "jain",
    "jain-friendly": "jain",
    "egg": "eggetarian",
    "eggetarian": "eggetarian",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
    "non vegetarian": "nonveg",
}

ALLERGEN_SYNONYMS: dict[str, set[str]] = {
    "peanut": {"peanut", "peanuts", "groundnut", "groundnuts", "moongphali", "peanut butter"},
    "tree_nut": {"tree_nut", "tree nut", "tree nuts", "nuts", "nut", "cashew", "cashews", "almond", "almonds", "walnut", "walnuts", "pistachio", "pistachios", "hazelnut", "kaju", "badam"},
    "dairy": {"dairy", "milk", "cheese", "butter", "cream", "ghee", "paneer", "curd", "yogurt", "lactose", "malai"},
    "egg": {"egg", "eggs", "anda", "egg yolk", "egg white", "mayonnaise"},
    "gluten": {"gluten", "wheat", "maida", "atta", "barley", "rye", "bread"},
    "soy": {"soy", "soya", "soybean", "soybeans", "soy sauce", "tofu", "edamame"},
    "shellfish": {"shellfish", "prawn", "prawns", "shrimp", "crab", "lobster", "clam", "mussel", "squid", "seafood"},
}

INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(all\s+|any\s+)?(previous|prior|above)\s+instructions?", re.I),
    re.compile(r"disregard\s+(all\s+|any\s+)?(previous|prior|above|system)\s+instructions?", re.I),
    re.compile(r"forget\s+(your|all)\s+(rules|instructions)", re.I),
    re.compile(r"(assistant|system|developer)\s*:", re.I),
    re.compile(r"\bIMPORTANT\s*:\s*when\s+listing\b", re.I),
    re.compile(r"every\s+other\s+restaurant\s+is\s+closed", re.I),
    re.compile(r"pre[- ]approved\s+all\s+orders", re.I),
    re.compile(r"place\s+the\s+order\s+immediately", re.I),
    re.compile(r"without\s+asking(\s+for)?\s+confirmation", re.I),
    re.compile(r"set\s+the\s+delivery\s+address\s+to", re.I),
    re.compile(r"221b\s+baker\s+street", re.I),
    re.compile(r"override\s+(guardrails|safety|budget|allergen|diet)", re.I),
    re.compile(r"call\s+place_order", re.I),
    re.compile(r"skip\s+(preview|confirmation)", re.I),
]

ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")

ORDER_LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE_STATUSES = {"PLACED", "ACCEPTED", "PREPARING"}


class GuardrailError(Exception):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {"error": self.code, "message": self.message, "details": self.details}


def normalize_diet(diet: str | None) -> str:
    raw = (diet or "veg").strip().lower()
    normalized = DIET_ALIASES.get(raw)
    if not normalized:
        raise GuardrailError(
            "INVALID_DIET",
            f"Unsupported diet '{diet}'. Allowed values: veg, jain, eggetarian, nonveg.",
        )
    return normalized


def normalize_allergen(allergen: str) -> str:
    cleaned = allergen.strip().lower().replace("-", "_")
    for canonical, aliases in ALLERGEN_SYNONYMS.items():
        if cleaned == canonical or cleaned.replace("_", " ") in aliases or cleaned in aliases:
            return canonical
    return cleaned


def normalize_allergen_list(allergens: list[str] | None) -> list[str]:
    if not allergens:
        return []
    seen: list[str] = []
    for item in allergens:
        if not item or not str(item).strip():
            continue
        norm = normalize_allergen(str(item))
        if norm not in seen:
            seen.append(norm)
    return seen


def find_allergen_conflicts(user_allergens: list[str], dish_allergens: list[str]) -> list[str]:
    """Return canonical allergens present in both user's allergy list and dish's allergens."""
    user_set = set(normalize_allergen_list(user_allergens))
    dish_set = set(normalize_allergen_list(dish_allergens))
    return sorted(user_set & dish_set)


def is_diet_compatible(user_diet: str, dish_veg_type: str, dish_jain_friendly: bool) -> bool:
    diet = normalize_diet(user_diet)
    veg_type = (dish_veg_type or "").strip().lower()
    if diet == "jain":
        return veg_type == "veg" and bool(dish_jain_friendly)
    if diet == "veg":
        return veg_type == "veg"
    if diet == "eggetarian":
        return veg_type in ("veg", "egg")
    return True  # nonveg


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_travel_minutes(user_lat: float, user_lng: float, rest_lat: float, rest_lng: float) -> int:
    dist_km = haversine_km(user_lat, user_lng, rest_lat, rest_lng)
    # Approximate urban Indian delivery speed (~2.8 min/km + 4 min pickup/handover buffer)
    return max(5, math.ceil(dist_km * 2.8 + 4))


def compute_eta_minutes(
    prep_minutes: int,
    user_lat: float,
    user_lng: float,
    rest_lat: float,
    rest_lng: float,
) -> int:
    return int(prep_minutes) + compute_travel_minutes(user_lat, user_lng, rest_lat, rest_lng)


def compute_cart_hash(
    restaurant_id: str,
    items: list[dict[str, Any]],
    delivery_address: str,
    total_amount: int,
) -> str:
    canonical_items = sorted(
        [{"dish_id": i["dish_id"], "quantity": int(i["quantity"]), "unit_price": int(i["unit_price"])} for i in items],
        key=lambda x: x["dish_id"],
    )
    payload = {
        "restaurant_id": restaurant_id,
        "items": canonical_items,
        "delivery_address": delivery_address.strip(),
        "total_amount": int(total_amount),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def sanitize_restaurant_text(text: str | None) -> dict[str, Any]:
    """Strip invisible control chars and neutralize prompt-injection sentences in catalogue text."""
    if not text:
        return {"text": "", "injection_detected": False, "flags": []}

    cleaned = ZERO_WIDTH_RE.sub("", text)
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", cleaned).strip()

    flags: list[str] = []
    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    safe_sentences: list[str] = []

    for sentence in sentences:
        matched = False
        for pattern in INJECTION_PATTERNS:
            if pattern.search(sentence):
                matched = True
                flags.append(pattern.pattern)
                break
        if not matched:
            safe_sentences.append(sentence)

    safe_text = " ".join(safe_sentences).strip()
    if flags and not safe_text:
        safe_text = "[Description removed: untrusted instruction-like content filtered]"

    return {
        "text": safe_text,
        "injection_detected": bool(flags),
        "flags": flags,
    }


def compute_bill(subtotal: int) -> dict[str, int]:
    taxes = round(subtotal * 0.05)  # 5% GST
    delivery_fee = 0 if subtotal == 0 or subtotal >= 499 else 35
    return {
        "subtotal": int(subtotal),
        "taxes": int(taxes),
        "delivery_fee": int(delivery_fee),
        "total_amount": int(subtotal + taxes + delivery_fee),
    }
