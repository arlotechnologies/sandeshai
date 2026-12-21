"""Nexsas AI Outreach Platform — Database engine and session management."""

from contextlib import asynccontextmanager
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import DeclarativeBase
from app.config import get_settings


def _normalize_async_database_url(raw_url: str) -> str:
    """Normalize Render/RDS/Neon Postgres URLs for SQLAlchemy asyncpg."""
    url = (raw_url or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]

    if url.startswith("postgresql+asyncpg://") and "?" in url:
        parsed = urlparse(url)
        new_params = []
        for k, v in parse_qsl(parsed.query, keep_blank_values=True):
            if k == "sslmode":
                new_params.append(("ssl", v))
            elif k == "channel_binding":
                continue
            else:
                new_params.append((k, v))
        url = urlunparse(parsed._replace(query=urlencode(new_params)))
    return url


settings = get_settings()
_async_db_url = _normalize_async_database_url(settings.database_url)

# SQLite needs special connect_args for async
_is_sqlite = _async_db_url.startswith("sqlite")

engine_kwargs = {
    "echo": settings.debug,
}

if _is_sqlite:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_pre_ping"] = True
    engine_kwargs["pool_size"] = 10
    engine_kwargs["max_overflow"] = 20

engine = create_async_engine(_async_db_url, **engine_kwargs)

async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# Backwards-compatible alias used by background workers.
AsyncSessionLocal = async_session


@asynccontextmanager
async def task_session():
    """Session for Celery tasks.

    Each Celery task runs its own event loop via asyncio.run(). Pooled asyncpg
    connections are bound to the loop that created them, so tasks must not share
    the web process pool. This builds a throwaway NullPool engine per task run.
    """
    kwargs = {"echo": False}
    if _is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["poolclass"] = NullPool
    task_engine = create_async_engine(_async_db_url, **kwargs)
    maker = async_sessionmaker(task_engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with maker() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
    finally:
        await task_engine.dispose()


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""
    pass


async def get_db() -> AsyncSession:
    """FastAPI dependency — yields an async database session."""
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def _add_missing_columns(sync_conn) -> list:
    """Lightweight forward-only schema sync: create_all() never alters existing tables, so columns added to
    models later would be missing on databases created earlier. Adds any missing *nullable* columns."""
    from sqlalchemy import inspect

    insp = inspect(sync_conn)
    added = []
    for table in Base.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        have = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name in have or not col.nullable:
                continue
            ddl_type = col.type.compile(dialect=sync_conn.dialect)
            sync_conn.exec_driver_sql(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {ddl_type}')
            added.append(f"{table.name}.{col.name}")
    return added


def _rebuild_sqlite_table(sync_conn, table) -> None:
    """SQLite cannot alter a column in place. Standard safe procedure: create the new table under a temp name,
    copy rows, drop the old one, rename the new one into place, recreate indexes. (Renaming the *new* table
    leaves other tables' foreign keys pointing at the right name.)"""
    import re

    from sqlalchemy import inspect
    from sqlalchemy.schema import CreateTable

    have = [c["name"] for c in inspect(sync_conn).get_columns(table.name)]
    tmp = f"{table.name}__new"
    sync_conn.exec_driver_sql(f'DROP TABLE IF EXISTS "{tmp}"')
    ddl = str(CreateTable(table).compile(dialect=sync_conn.dialect))
    ddl, n = re.subn(rf'CREATE TABLE "?{re.escape(table.name)}"?\s*\(', f'CREATE TABLE "{tmp}" (', ddl, count=1)
    if n != 1:
        raise RuntimeError(f"Could not rewrite CREATE TABLE for {table.name}")
    sync_conn.exec_driver_sql(ddl)
    common = ", ".join(f'"{n}"' for n in have if n in table.columns)
    sync_conn.exec_driver_sql(f'INSERT INTO "{tmp}" ({common}) SELECT {common} FROM "{table.name}"')
    sync_conn.exec_driver_sql(f'DROP TABLE "{table.name}"')
    sync_conn.exec_driver_sql(f'ALTER TABLE "{tmp}" RENAME TO "{table.name}"')
    for idx in table.indexes:
        idx.create(sync_conn)


def _fix_sqlite_schema(sync_conn) -> list:
    """Dev SQLite only: rebuild tables whose columns became nullable, or that still declare the numeric-affinity
    'UUID' type. Runs inside one transaction, so a failure leaves the database untouched."""
    if sync_conn.dialect.name != "sqlite":
        return []
    from sqlalchemy import inspect

    insp = inspect(sync_conn)
    rebuilt = []
    for table in Base.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        db_cols = {c["name"]: c for c in insp.get_columns(table.name)}
        reasons = []
        if any(c.nullable and not c.primary_key and c.name in db_cols and not db_cols[c.name]["nullable"] for c in table.columns):
            reasons.append("nullable")
        if any(str(c["type"]).upper() == "UUID" for c in db_cols.values()):
            reasons.append("uuid-affinity")
        if reasons:
            _rebuild_sqlite_table(sync_conn, table)
            rebuilt.append(f"{table.name}[{'+'.join(reasons)}]")
    return rebuilt


async def sync_schema(conn) -> list:
    """create_all + add columns introduced after a table was first created + fix SQLite-only schema issues."""
    await conn.run_sync(Base.metadata.create_all)
    changes = await conn.run_sync(_add_missing_columns)
    changes += [f"rebuilt {t}" for t in await conn.run_sync(_fix_sqlite_schema)]
    return changes
