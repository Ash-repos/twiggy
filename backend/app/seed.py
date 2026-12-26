import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import DATASET_DIR
from app.db import SessionLocal, init_db
from app.models import Dish, Restaurant


def seed_database(db: Session, dataset_dir: Path = DATASET_DIR) -> dict[str, int]:
    restaurants_path = dataset_dir / "restaurants.json"
    dishes_path = dataset_dir / "dishes.json"
    if not restaurants_path.exists() or not dishes_path.exists():
        raise FileNotFoundError(f"Dataset files not found in {dataset_dir}")

    restaurants_data = json.loads(restaurants_path.read_text(encoding="utf-8"))
    dishes_data = json.loads(dishes_path.read_text(encoding="utf-8"))

    existing_r = {row[0] for row in db.query(Restaurant.id).all()}
    new_r = 0
    for r in restaurants_data:
        if r["id"] in existing_r:
            continue
        db.add(
            Restaurant(
                id=r["id"],
                name=r["name"],
                city=r["city"],
                cuisine=r["cuisine"],
                description=r["description"],
                lat=float(r["lat"]),
                lng=float(r["lng"]),
                rating=float(r["rating"]),
                open_hours=r["open_hours"],
                is_open=bool(r["is_open"]),
                price_band=int(r["price_band"]),
            )
        )
        new_r += 1
    db.flush()

    existing_d = {row[0] for row in db.query(Dish.id).all()}
    new_d = 0
    for d in dishes_data:
        if d["id"] in existing_d:
            continue
        db.add(
            Dish(
                id=d["id"],
                restaurant_id=d["restaurant_id"],
                name=d["name"],
                veg_type=d["veg_type"],
                jain_friendly=bool(d["jain_friendly"]),
                spice_level=int(d["spice_level"]),
                allergens=list(d.get("allergens") or []),
                price=int(d["price"]),
                prep_minutes=int(d["prep_minutes"]),
                rating=float(d["rating"]),
            )
        )
        new_d += 1

    db.commit()
    return {
        "restaurants_added": new_r,
        "dishes_added": new_d,
        "restaurants_total": db.query(Restaurant).count(),
        "dishes_total": db.query(Dish).count(),
    }


if __name__ == "__main__":
    init_db()
    with SessionLocal() as session:
        result = seed_database(session)
        print("Seed complete:", result)
