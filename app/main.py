from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.core.config import settings, table_to_dbs
from app.core.database import dispose_all_engines
from app.core.logging import setup_logging, get_logger
from app.api.tables import router as tables_router

setup_logging()
logger = get_logger(__name__)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting up — {len(table_to_dbs)} tables mapped across databases")
    yield
    logger.info("Shutting down — disposing database engines")
    await dispose_all_engines()


app = FastAPI(title=settings.APP_NAME, debug=settings.DEBUG, lifespan=lifespan)

app.include_router(tables_router, prefix="/api")


@app.get("/")
async def dashboard():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health")
async def health():
    return {"status": "ok"}
