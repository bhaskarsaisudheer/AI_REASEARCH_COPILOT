import logging

from app.database import SessionLocal
from app.models import Document
from app.rag.chunking import chunk_text
from app.rag.store import MemoryStore
from app.seed_data import SEED_DOCUMENTS

logger = logging.getLogger("copilot.library")


def document_payload(doc: Document) -> dict:
    preview = " ".join(doc.content.split())[:180]
    return {
        "id": doc.id,
        "title": doc.title,
        "source": doc.source,
        "preview": preview,
        "chunk_count": doc.chunk_count,
        "created_at": doc.created_at,
    }


def create_document(db, store: MemoryStore, *, title: str, content: str, source: str) -> Document:
    doc = Document(
        title=title.strip()[:200],
        source=(source or "upload").strip()[:200] or "upload",
        content=content.strip(),
        chunk_count=0,
    )
    db.add(doc)
    db.flush()
    try:
        doc.chunk_count = store.add_document(str(doc.id), doc.title, doc.source, doc.content)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(doc)
    return doc


def delete_document(db, store: MemoryStore, doc: Document) -> None:
    store.delete_document(str(doc.id))
    db.delete(doc)
    db.commit()


def save_note(title: str, content: str) -> dict:
    from app.rag.store import get_store

    db = SessionLocal()
    try:
        doc = create_document(db, get_store(), title=title, content=content, source="agent-note")
        return {"saved": True, "id": str(doc.id), "title": doc.title, "chunks": doc.chunk_count}
    finally:
        db.close()


def seed_if_empty(db, store: MemoryStore) -> int:
    if db.query(Document).count() > 0:
        return 0
    for item in SEED_DOCUMENTS:
        create_document(db, store, title=item["title"], content=item["content"], source=item["source"])
    logger.info("seeded %s starter documents", len(SEED_DOCUMENTS))
    return len(SEED_DOCUMENTS)


def sync_documents(db, store: MemoryStore) -> bool:
    docs = db.query(Document).all()
    expected = {str(doc.id): len(chunk_text(doc.content)) for doc in docs}
    if store.indexed_counts() == expected:
        return False
    logger.info("rebuilding semantic memory from %s documents", len(docs))
    store.reset()
    for doc in docs:
        doc.chunk_count = store.add_document(str(doc.id), doc.title, doc.source, doc.content)
    db.commit()
    return True
