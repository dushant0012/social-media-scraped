from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import BASE_DIR, get_settings

_url = get_settings().database_url
if _url.startswith("sqlite:///./"):
    _url = "sqlite:///" + (BASE_DIR / _url.removeprefix("sqlite:///./")).as_posix()
engine = create_engine(_url, connect_args={"check_same_thread": False, "timeout": 60} if _url.startswith("sqlite") else {})

if _url.startswith("sqlite"):
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(conn, _):
        # WAL lets the dashboard read while a sync job writes; busy_timeout waits instead of failing with "database is locked"
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=60000")
        cur.close()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


@contextmanager
def session_scope():
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def get_db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()
