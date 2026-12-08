import logging

from app.database import SessionLocal, init_db
from app.rag.store import get_store
from app.services.library import seed_if_empty, sync_documents

logger = logging.getLogger("copilot")


def bootstrap() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    init_db()
    store = get_store()
    db = SessionLocal()
    try:
        seeded = seed_if_empty(db, store)
        rebuilt = sync_documents(db, store)
        logger.info(
            "memory ready seeded=%s rebuilt=%s chunks=%s backend=%s",
            seeded,
            rebuilt,
            store.count(),
            store.backend,
        )
    finally:
        db.close()
