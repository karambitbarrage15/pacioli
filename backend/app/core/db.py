from collections.abc import Generator
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _build_engine(database_url: str) -> Engine:
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        future=True,
        pool_pre_ping=not is_sqlite,
    )

    if is_sqlite:
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return engine


_settings = get_settings()
engine: Engine = _build_engine(_settings.sqlalchemy_database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def reconfigure_database(database_url: str) -> Engine:
    """Rebind global engine/sessionmaker (used by tests and CLI tools)."""
    global engine, SessionLocal
    engine.dispose()
    engine = _build_engine(database_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return engine


def install_immutability_triggers(target_engine: Engine | None = None) -> None:
    """Install DB-level triggers blocking UPDATE/DELETE on immutable ledger & audit tables."""
    eng = target_engine or engine
    dialect = eng.dialect.name
    immutable_tables = ("ledger_entries", "audit_events")

    with eng.begin() as conn:
        if dialect == "sqlite":
            for tbl in immutable_tables:
                conn.execute(text(f"DROP TRIGGER IF EXISTS trg_{tbl}_no_update"))
                conn.execute(text(f"DROP TRIGGER IF EXISTS trg_{tbl}_no_delete"))
                conn.execute(
                    text(
                        f"""
                        CREATE TRIGGER trg_{tbl}_no_update
                        BEFORE UPDATE ON {tbl}
                        BEGIN
                            SELECT RAISE(ABORT, '{tbl} is immutable and cannot be updated');
                        END;
                        """
                    )
                )
                conn.execute(
                    text(
                        f"""
                        CREATE TRIGGER trg_{tbl}_no_delete
                        BEFORE DELETE ON {tbl}
                        BEGIN
                            SELECT RAISE(ABORT, '{tbl} is immutable and cannot be deleted');
                        END;
                        """
                    )
                )
        elif dialect == "postgresql":
            conn.execute(
                text(
                    """
                    CREATE OR REPLACE FUNCTION prevent_immutable_mutation()
                    RETURNS TRIGGER AS $$
                    BEGIN
                        RAISE EXCEPTION '% is immutable and cannot be modified', TG_TABLE_NAME;
                    END;
                    $$ LANGUAGE plpgsql;
                    """
                )
            )
            for tbl in immutable_tables:
                conn.execute(text(f"DROP TRIGGER IF EXISTS trg_{tbl}_immutable ON {tbl}"))
                conn.execute(
                    text(
                        f"""
                        CREATE TRIGGER trg_{tbl}_immutable
                        BEFORE UPDATE OR DELETE ON {tbl}
                        FOR EACH ROW EXECUTE FUNCTION prevent_immutable_mutation();
                        """
                    )
                )


def init_db(target_engine: Engine | None = None) -> None:
    eng = target_engine or engine
    import app.models  # noqa: F401
    Base.metadata.create_all(bind=eng)
    install_immutability_triggers(eng)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
