"""Local dev entry point: `python run.py`.

On Windows, psycopg's async Postgres checkpointer requires a SelectorEventLoop —
asyncio's default ProactorEventLoop can't run it. `uvicorn app.main:app` creates its
event loop (Proactor, by default) before it ever imports app.main, so setting the
policy inside app.main is too late for that invocation. Setting it here, before
uvicorn.run() creates anything, is the fix. On Linux/production this distinction
doesn't exist and `uvicorn app.main:app` works directly.
"""
import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uvicorn

if __name__ == "__main__":
    # No reload=True here: uvicorn's reloader respawns a fresh subprocess that re-imports
    # app.main on its own, which would hit the same Proactor/Selector ordering problem again.
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
