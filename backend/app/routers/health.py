from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.llm.router import probe_providers
from app.models import Document
from app.rag.store import get_store
from app.config import get_settings

router = APIRouter(tags=["system"])


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/status")
async def status(db: Session = Depends(get_db)):
    settings = get_settings()
    providers = await probe_providers()
    store = get_store()
    return {
        "database": "ok",
        "documents": db.query(Document).count(),
        "memory_chunks": store.count(),
        "routing_mode": settings.routing_mode,
        "embedding_backend": store.backend,
        "providers": {
            "openai": {"configured": providers.openai, "model": settings.openai_model},
            "llama": {
                "reachable": providers.llama,
                "model": settings.llama_model,
                "base_url": settings.llama_base_url,
            },
        },
    }
