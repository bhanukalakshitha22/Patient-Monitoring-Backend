import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import api_router
from app.services.agent import checkpointer as agent_checkpointer

if sys.platform == "win32":
    # psycopg (used by the Postgres checkpointer) requires a SelectorEventLoop on Windows —
    # asyncio's default ProactorEventLoop can't run it in async mode.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await agent_checkpointer.get_graph()  # warm up the agent graph + checkpointer connection
    yield
    await agent_checkpointer.aclose()


app = FastAPI(title="Patient Monitoring API", version="0.1.0", lifespan=lifespan)

app.include_router(api_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
