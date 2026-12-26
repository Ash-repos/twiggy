from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

_engine: Engine | None = None
_engine_url: str | None = None
_SessionLocal: sessionmaker | None = None


def get_engine() -> Engine:
    """Lazily create/refresh the SQLAlchemy engine using the live runtime DATABASE_URL."""
    global _engine, _engine_url, _SessionLocal
    url = settings.sqlalchemy_database_url
    if _engine is None or _engine_url != url:
        kwargs: dict = {
            "future": True,
            "pool_pre_ping": True,
            "pool_size": 5,
            "max_overflow": 10,
            "pool_recycle": 300,
        }
        # Supabase Transaction Pooler (PgBouncer port 6543) requires disabling psycopg3 server-side prepared statements
        if settings.is_supabase_pooler:
            kwargs["connect_args"] = {"prepare_threshold": None}
        _engine = create_engine(url, **kwargs)
        _engine_url = url
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return _engine


def SessionLocal() -> Session:
    get_engine()
    assert _SessionLocal is not None
    return _SessionLocal()


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    from app import models  # noqa: F401
    Base.metadata.create_all(bind=get_engine())


def ping_db() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
