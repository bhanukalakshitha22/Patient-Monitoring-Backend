import asyncio
from contextlib import AsyncExitStack

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.state import CompiledStateGraph

from app.core.config import get_settings
from app.services.agent.graph import build_graph

_graph: CompiledStateGraph | None = None
_exit_stack: AsyncExitStack | None = None
_lock = asyncio.Lock()


def _psycopg_conn_string(database_url: str) -> str:
    # asyncpg (used for the app's own SQLAlchemy engine) and psycopg (used by the LangGraph
    # Postgres checkpointer) want the same DSN minus the SQLAlchemy dialect suffix.
    return database_url.replace("postgresql+asyncpg://", "postgresql://")


async def _build_checkpointer(exit_stack: AsyncExitStack) -> BaseCheckpointSaver:
    database_url = get_settings().database_url
    if not database_url.startswith("postgresql"):
        # Non-Postgres backends (e.g. the sqlite test harness) can't use the Postgres
        # checkpointer at all — fall back to an in-memory one rather than pausing on a DB
        # that doesn't support it.
        return InMemorySaver()

    from psycopg.rows import dict_row
    from psycopg_pool import AsyncConnectionPool

    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    conn_string = _psycopg_conn_string(database_url)
    # A real pool (not a single shared connection) so concurrent conversations/requests
    # don't serialize on one psycopg connection.
    pool = AsyncConnectionPool(
        conn_string,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=False,
    )
    await exit_stack.enter_async_context(pool)
    checkpointer = AsyncPostgresSaver(pool)
    await checkpointer.setup()
    return checkpointer


async def get_graph() -> CompiledStateGraph:
    """Return the compiled agent graph, building it (and its checkpointer) on first use.

    Paused conversations (awaiting a patient reply or a doctor's bed-request decision) are
    checkpointed here, so this must be a process-wide singleton keyed by nothing but the
    LangGraph thread_id (= conversation id) — see runner.py.
    """
    global _graph, _exit_stack
    if _graph is not None:
        return _graph
    async with _lock:
        if _graph is not None:
            return _graph
        exit_stack = AsyncExitStack()
        checkpointer = await _build_checkpointer(exit_stack)
        _exit_stack = exit_stack
        _graph = build_graph().compile(checkpointer=checkpointer)
        return _graph


async def aclose() -> None:
    """Close the underlying checkpointer connection (e.g. the Postgres pool) on shutdown."""
    global _graph, _exit_stack
    if _exit_stack is not None:
        await _exit_stack.aclose()
    _graph = None
    _exit_stack = None
