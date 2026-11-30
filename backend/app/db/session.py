import logging
from typing import Generator, Optional
from sqlalchemy import create_engine, Engine
from sqlalchemy.orm import sessionmaker, Session
from ..core.config import settings
from .base import Base
# Ensure models are imported so Base.metadata knows about all tables
from .models.project import ProjectModel
from .models.job import JobModel

logger = logging.getLogger("mimic.db")

_engine: Optional[Engine] = None
_session_factory = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        db_url = settings.get_database_url()
        connect_args = {}
        if db_url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        _engine = create_engine(
            db_url,
            connect_args=connect_args,
            pool_pre_ping=True
        )
    return _engine


def get_session_factory():
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())
    return _session_factory


def SessionLocal() -> Session:
    """Creates a new SQLAlchemy session."""
    factory = get_session_factory()
    return factory()


def init_db() -> None:
    """Creates all database tables if they do not exist."""
    try:
        engine = get_engine()
        Base.metadata.create_all(bind=engine)
        db_type = settings.get_database_url().split("://")[0]
        logger.info(f"Database tables initialized successfully on dialect '{db_type}'")
    except Exception as e:
        logger.error(f"Failed to initialize database tables: {e}")
        raise


def get_db() -> Generator[Session, None, None]:
    """FastAPI database session dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Module-level engine export for compatibility with scripts and test fixtures
try:
    engine = get_engine()
except Exception:
    engine = None
