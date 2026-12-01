import os
import pytest
from typing import Generator
from fastapi.testclient import TestClient

# Set test environment
TEST_DB_FILE = "/tmp/test_mimic_unit.db"
if os.path.exists(TEST_DB_FILE):
    os.remove(TEST_DB_FILE)

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_FILE}"
os.environ["STORAGE_LOCAL_DIR"] = "/tmp/test_mimic_storage"
os.environ["STATIC_DIR"] = os.path.abspath(os.path.join(os.path.dirname(__file__), "../static"))

from backend.app.core.config import settings
from backend.app.db.base import Base
from backend.app.db.session import engine, SessionLocal, get_db
from backend.main import app


@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    os.makedirs("/tmp/test_mimic_storage", exist_ok=True)
    Base.metadata.create_all(bind=engine)
    yield
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except Exception:
            pass


@pytest.fixture(autouse=True)
def clean_db():
    # Clean tables before each test
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def db_session() -> Generator:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


# ---------------------------------------------------------------------------
# Minimal asyncio support for `@pytest.mark.asyncio` tests.
# pytest-asyncio is not in requirements.txt; this hook runs coroutine tests on a
# fresh event loop so the async suites execute instead of being skipped.
# If pytest-asyncio is installed it takes precedence.
# ---------------------------------------------------------------------------
import asyncio
import inspect


def pytest_configure(config):
    config.addinivalue_line("markers", "asyncio: run the test inside an asyncio event loop")


@pytest.hookimpl(tryfirst=True)
def pytest_pyfunc_call(pyfuncitem):
    if pyfuncitem.config.pluginmanager.hasplugin("asyncio"):
        return None
    if inspect.iscoroutinefunction(pyfuncitem.obj):
        funcargs = pyfuncitem.funcargs
        argnames = pyfuncitem._fixtureinfo.argnames
        kwargs = {name: funcargs[name] for name in argnames}
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(pyfuncitem.obj(**kwargs))
        finally:
            loop.close()
        return True
    return None
