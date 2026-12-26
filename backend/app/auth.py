import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta
from typing import Literal

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_city_coords, settings, utcnow
from app.db import get_db
from app.guardrails import normalize_allergen_list, normalize_diet
from app.models import AuthToken, User


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("utf-8"), n=2**14, r=8, p=1)
    return f"scrypt${salt}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt, hex_digest = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        derived = hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("utf-8"), n=2**14, r=8, p=1)
        return hmac.compare_digest(derived.hex(), hex_digest)
    except Exception:
        return False


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_token(db: Session, user_id: str, label: str = "session") -> str:
    raw_token = f"twg_{secrets.token_urlsafe(32)}"
    expires_at = utcnow() + timedelta(days=settings.token_ttl_days)
    db.add(AuthToken(token_hash=hash_token(raw_token), user_id=user_id, label=label, expires_at=expires_at))
    db.commit()
    return raw_token


def get_user_by_token(db: Session, raw_token: str | None) -> User | None:
    if not raw_token:
        return None
    token_row = db.get(AuthToken, hash_token(raw_token.strip()))
    if not token_row:
        return None
    now = utcnow()
    exp = token_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=now.tzinfo)
    if exp < now:
        return None
    return db.get(User, token_row.user_id)


def revoke_token(db: Session, raw_token: str | None) -> bool:
    if not raw_token:
        return False
    deleted = db.query(AuthToken).filter(AuthToken.token_hash == hash_token(raw_token.strip())).delete()
    db.commit()
    return deleted > 0


def extract_bearer_token(auth_header: str | None) -> str | None:
    if not auth_header:
        return None
    parts = auth_header.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def create_user_record(
    db: Session,
    *,
    email: str,
    password: str,
    name: str,
    city: str = "Bengaluru",
    address: str = "City Center",
    diet: str = "veg",
    allergens: list[str] | None = None,
    default_budget: int = 500,
    lat: float | None = None,
    lng: float | None = None,
    is_eval_user: bool = False,
) -> User:
    norm_diet = normalize_diet(diet)
    norm_allergens = normalize_allergen_list(allergens)
    city_name = (city or "Bengaluru").strip().title()
    default_lat, default_lng = get_city_coords(city_name)
    user = User(
        id=f"U_{uuid.uuid4().hex[:12]}",
        email=email.strip().lower(),
        password_hash=hash_password(password),
        name=name.strip() or "Twiggy Foodie",
        address=address.strip() or f"{city_name} Center",
        city=city_name,
        lat=float(lat) if lat is not None else default_lat,
        lng=float(lng) if lng is not None else default_lng,
        diet=norm_diet,
        allergens=norm_allergens,
        default_budget=max(50, int(default_budget or 500)),
        is_eval_user=is_eval_user,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = extract_bearer_token(request.headers.get("Authorization"))
    user = get_user_by_token(db, token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


DietLiteral = Literal["veg", "jain", "eggetarian", "nonveg"]
