"""
Unified Agno Agent Manager — single entry point.

Collections used in the `prometheus` MongoDB database:
  agents   → agent configurations
  teams    → team configurations + member agent_ids
  sessions → chat session metadata (session_id, team_id, message_count …)
  state    → agno internal chat history / state (managed by agno MongoDb adapter)

Run:
    uv run python server.py
    # or with auto-reload during development:
    uv run uvicorn server:app --reload
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import connect_db, disconnect_db
from api.router.agent_router import router as agents_router
from api.router.team_router import router as teams_router
from api.router.session_router import router as sessions_router
from api.router.tool_router import router as tools_router
from api.router.workflow_router import router as workflows_router
from api.service.memory_service import setup_memory, teardown_memory


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    await setup_memory()
    yield
    await teardown_memory()
    await disconnect_db()


app = FastAPI(
    title="Agno Agent Manager",
    description=(
        "Dynamically create agents and teams, open chat sessions, "
        "and converse with agno-powered multi-agent teams. "
        "All state is persisted in MongoDB Atlas."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents_router)
app.include_router(teams_router)
app.include_router(sessions_router)
app.include_router(tools_router)
app.include_router(workflows_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="0.0.0.0", port=8888, reload=True)
