import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.database import init_db
from app.scheduler import start_scheduler, stop_scheduler
from app.api.routes import players, search, data

logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting ScoutDesk API...")
    await init_db()
    start_scheduler()
    yield
    stop_scheduler()
    logger.info("ScoutDesk API shut down.")


app = FastAPI(
    title="ScoutDesk API",
    description="Football transfer target identification using advanced statistics.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],  # Vite + CRA dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(players.router, prefix="/api")
app.include_router(search.router, prefix="/api")
app.include_router(data.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "ScoutDesk"}
