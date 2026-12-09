from datetime import datetime, timezone
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import get_settings


class Base(DeclarativeBase):
    pass


def now() -> datetime:
    return datetime.now(timezone.utc)


@lru_cache
def engine():
    url = get_settings().database_url
    kw = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        import os

        path = url.split("///", 1)[-1]
        if path and path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        kw = {"connect_args": {"check_same_thread": False}}
    return create_async_engine(url, **kw)


@lru_cache
def sessionmaker() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine(), expire_on_commit=False)


async def get_session():
    async with sessionmaker()() as s:
        yield s


async def create_all():
    from . import models  # noqa: F401

    async with engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
