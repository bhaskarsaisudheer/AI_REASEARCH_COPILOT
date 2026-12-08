from contextlib import asynccontextmanager
import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.bootstrap import bootstrap
from app.config import get_settings
from app.routers import health, memory, sessions


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await asyncio.to_thread(bootstrap)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Research Copilot", version="1.0.0", lifespan=lifespan)
    origins = [item.strip() for item in settings.cors_origins.split(",") if item.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router, prefix="/api")
    app.include_router(sessions.router, prefix="/api")
    app.include_router(memory.router, prefix="/api")

    @app.get("/")
    def root():
        return {"name": "Research Copilot API", "docs": "/docs", "health": "/api/health"}

    return app


app = create_app()
