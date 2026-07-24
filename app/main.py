import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=[get_settings().frontend_origin],
    # Vite picks the next free port (5174, 5175, ...) when 5173 is already in use, so also
    # allow any localhost port in dev rather than making frontend_origin a moving target.
    allow_origin_regex=r"^http://localhost:\d+$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
