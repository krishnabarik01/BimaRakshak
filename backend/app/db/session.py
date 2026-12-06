from typing import AsyncGenerator, Optional
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

settings = get_settings()


class Base(DeclarativeBase):
    pass


def _build_async_db_url(raw_url: str) -> str:
    if not raw_url:
        return ""
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+asyncpg://", 1)
    return raw_url


DATABASE_URL = _build_async_db_url(settings.DATABASE_URL)

engine = (
    create_async_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=15,
        echo=False,
    )
    if DATABASE_URL
    else None
)

AsyncSessionLocal = (
    async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    if engine
    else None
)


async def apply_rls_context(
    session: AsyncSession,
    user_id: Optional[str],
    role: str,
    insurer_id: Optional[str] = None,
) -> None:
    """Bind PostgreSQL session-local RLS context variables and switch to authenticated role."""
    await session.execute(text("SET LOCAL ROLE authenticated"))
    await session.execute(
        text("SELECT set_config('app.current_user_id', :uid, true)"),
        {"uid": str(user_id) if user_id else ""},
    )
    await session.execute(
        text("SELECT set_config('app.current_role', :role, true)"),
        {"role": role},
    )
    await session.execute(
        text("SELECT set_config('app.current_insurer_id', :iid, true)"),
        {"iid": str(insurer_id) if insurer_id else ""},
    )


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    if AsyncSessionLocal is None:
        raise RuntimeError(
            "DATABASE_URL is not configured in backend/.env. "
            "Provide your Supabase PostgreSQL connection string."
        )
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
