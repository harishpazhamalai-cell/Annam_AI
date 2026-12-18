from contextlib import asynccontextmanager
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.config.settings import settings
from app.database.mongodb import db_manager
from app.middleware.rate_limit import SimpleRateLimitMiddleware
from app.routes import admin, ai, auth, donations, maps, ngos, notifications, public, volunteers, ws
from app.services.seed_service import seed_initial_data

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        RotatingFileHandler(str(LOGS_DIR / "annam_ai.log"), maxBytes=2_000_000, backupCount=3, encoding="utf-8"),
    ],
)
logger = logging.getLogger("annam_ai.app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Path(settings.DATA_DIR).mkdir(parents=True, exist_ok=True)
    await db_manager.connect()
    await seed_initial_data()
    yield
    await db_manager.disconnect()


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-Powered Food Donation and Smart Redistribution Platform API",
    version="1.1.0",
    lifespan=lifespan,
)

_frontend_origins = [
    origin.strip().rstrip("/")
    for origin in settings.FRONTEND_URL.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        *_frontend_origins,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SimpleRateLimitMiddleware)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again shortly."},
    )


uploads_dir = Path(settings.UPLOAD_DIR)
uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")

for route_module in (
    public.router,
    auth.router,
    donations.router,
    ngos.router,
    volunteers.router,
    admin.router,
    ai.router,
    notifications.router,
    maps.router,
    ws.router,
):
    app.include_router(route_module, prefix=settings.API_PREFIX)


@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "docs_url": "/docs",
        "health_url": f"{settings.API_PREFIX}/health",
        "ws_url": f"{settings.API_PREFIX}/ws",
    }
