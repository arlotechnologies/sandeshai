"""Initialize database tables for local dev."""
import asyncio
from app.database import Base, engine
from app.models.models import *  # load all models into Base metadata

async def init():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Database tables initialized successfully!")

if __name__ == "__main__":
    asyncio.run(init())
