from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from app.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.database_url,
    echo=settings.environment == "development",
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    """Dependency to inject an async DB session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def create_tables():
    """Create all tables (used in development/testing)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def enable_rls_policies(session: AsyncSession):
    """
    Enable PostgreSQL Row-Level Security on all tenant-scoped tables.
    Called once during app startup / migration.
    """
    rls_statements = [
        # Enable RLS on each table
        "ALTER TABLE customers ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE reservations ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE whatsapp_messages ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE review_requests ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE users ENABLE ROW LEVEL SECURITY",

        # Create policies: app sets current_tenant_id in session variable
        """
        DO $$ BEGIN
          IF NOT EXISTS (
            SELECT 1 FROM pg_policies
            WHERE tablename = 'customers' AND policyname = 'tenant_isolation'
          ) THEN
            CREATE POLICY tenant_isolation ON customers
              USING (tenant_id::text = current_setting('app.current_tenant_id', TRUE));
          END IF;
        END $$
        """,
        """
        DO $$ BEGIN
          IF NOT EXISTS (
            SELECT 1 FROM pg_policies
            WHERE tablename = 'reservations' AND policyname = 'tenant_isolation'
          ) THEN
            CREATE POLICY tenant_isolation ON reservations
              USING (tenant_id::text = current_setting('app.current_tenant_id', TRUE));
          END IF;
        END $$
        """,
        """
        DO $$ BEGIN
          IF NOT EXISTS (
            SELECT 1 FROM pg_policies
            WHERE tablename = 'whatsapp_messages' AND policyname = 'tenant_isolation'
          ) THEN
            CREATE POLICY tenant_isolation ON whatsapp_messages
              USING (tenant_id::text = current_setting('app.current_tenant_id', TRUE));
          END IF;
        END $$
        """,
        """
        DO $$ BEGIN
          IF NOT EXISTS (
            SELECT 1 FROM pg_policies
            WHERE tablename = 'review_requests' AND policyname = 'tenant_isolation'
          ) THEN
            CREATE POLICY tenant_isolation ON review_requests
              USING (tenant_id::text = current_setting('app.current_tenant_id', TRUE));
          END IF;
        END $$
        """,
    ]
    for stmt in rls_statements:
        try:
            await session.execute(text(stmt))
        except Exception:
            pass  # Policies may already exist
    await session.commit()
