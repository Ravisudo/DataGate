"""SQLite engine setup, WAL configuration, session factory, and schema initialization."""

from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Optional

from sqlalchemy import Engine, create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker

from datagate.models.db_models import Base, SchemaMigration

CURRENT_SCHEMA_VERSION = 2


def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA synchronous=NORMAL;")
    cursor.execute("PRAGMA busy_timeout=5000;")
    cursor.close()


class DatabaseManager:
    """Manages SQLAlchemy engine, migrations, and transactional sessions for SQLite."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        if str(db_path) != ":memory:":
            db_path.parent.mkdir(parents=True, exist_ok=True)
            url = f"sqlite:///{db_path.as_posix()}"
        else:
            url = "sqlite:///:memory:"

        self.engine: Engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )
        event.listen(self.engine, "connect", _configure_sqlite_pragmas)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
        self.initialize()

    def initialize(self) -> None:
        Base.metadata.create_all(bind=self.engine)
        with self.session_scope() as session:
            # Ensure legacy v1 SQLite databases get boxes_json added cleanly
            cols = {
                row[1]
                for row in session.execute(text("PRAGMA table_info(scanned_images)")).all()
            }
            if "boxes_json" not in cols:
                session.execute(
                    text("ALTER TABLE scanned_images ADD COLUMN boxes_json JSON NOT NULL DEFAULT '[]'")
                )

            existing = session.execute(
                select(SchemaMigration).where(SchemaMigration.version == CURRENT_SCHEMA_VERSION)
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    SchemaMigration(
                        version=CURRENT_SCHEMA_VERSION,
                        description="Add ScannedImage.boxes_json for interactive bounding-box overlays",
                    )
                )

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        session: Session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


_default_db_manager: Optional[DatabaseManager] = None


def get_db_manager(db_path: Optional[Path] = None) -> DatabaseManager:
    global _default_db_manager
    if db_path is not None:
        return DatabaseManager(db_path)
    if _default_db_manager is None:
        from datagate.config import get_app_config

        _default_db_manager = DatabaseManager(get_app_config().resolved_db_path)
    return _default_db_manager
