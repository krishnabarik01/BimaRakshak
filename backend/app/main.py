from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import damage as damage_v1
from app.api.v1 import fraud as fraud_v1
from app.api.v1.router import api_v1_router
from app.core.config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not (settings.JWT_SECRET or "").strip():
        raise RuntimeError("JWT_SECRET environment variable must be set before starting the server.")
    if (settings.APP_ENV or "").lower() == "production" and len(settings.JWT_SECRET.strip()) < 16:
        raise RuntimeError("JWT_SECRET must be at least 16 characters in production.")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Unified Crop Insurance, Micro-Insurance & AI-Powered Claims Intelligence Platform",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

allowed_origins = [
    o.strip().rstrip("/")
    for o in (settings.FRONTEND_ORIGIN or "").split(",")
    if o.strip()
] or ["http://localhost:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=(settings.FRONTEND_ORIGIN_REGEX or "").strip() or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

uploads_path = Path(settings.LOCAL_UPLOAD_DIR)
uploads_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_path)), name="uploads")

# Primary versioned API routes
app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)

# Convenience aliases matching /api/damage/assess and /api/fraud/score specs
app.include_router(damage_v1.router, prefix="/api")
app.include_router(fraud_v1.router, prefix="/api")


@app.exception_handler(RuntimeError)
async def runtime_error_handler(_request: Request, exc: RuntimeError):
    return JSONResponse(status_code=500, content={"detail": str(exc)})


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "ok",
        "service": "bimarakshak-ai-backend",
        "version": "1.0.0",
    }
