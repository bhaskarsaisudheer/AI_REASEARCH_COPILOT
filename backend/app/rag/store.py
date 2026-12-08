import logging
import threading
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import get_settings
from app.rag.chunking import chunk_text
from app.rag.embeddings import build_embedding

logger = logging.getLogger("copilot.memory")

_store: "MemoryStore | None" = None
_store_guard = threading.Lock()


class MemoryStore:
    def __init__(self, path: str, backend: str) -> None:
        Path(path).mkdir(parents=True, exist_ok=True)
        self.embedding, self.backend = build_embedding(backend)
        self.name = f"research_memory_{self.backend}"
        self._lock = threading.RLock()
        self.client = chromadb.PersistentClient(
            path=path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self.collection = self._open()

    def _open(self):
        return self.client.get_or_create_collection(
            name=self.name,
            embedding_function=self.embedding,
        )

    def count(self) -> int:
        with self._lock:
            return self.collection.count()

    def add_document(self, document_id: str, title: str, source: str, content: str) -> int:
        chunks = chunk_text(content)
        if not chunks:
            return 0
        ids = [f"{document_id}:{index}" for index in range(len(chunks))]
        metadatas = [
            {
                "document_id": document_id,
                "title": title[:200],
                "source": source[:200],
                "chunk_index": index,
            }
            for index in range(len(chunks))
        ]
        with self._lock:
            self.collection.upsert(ids=ids, documents=chunks, metadatas=metadatas)
        return len(chunks)

    def delete_document(self, document_id: str) -> None:
        with self._lock:
            try:
                self.collection.delete(where={"document_id": document_id})
            except Exception:
                logger.warning("could not delete chunks for %s", document_id, exc_info=True)

    def reset(self) -> None:
        with self._lock:
            self.client.delete_collection(self.name)
            self.collection = self._open()

    def indexed_counts(self) -> dict[str, int]:
        with self._lock:
            total = self.collection.count()
            if total == 0:
                return {}
            payload = self.collection.get(include=["metadatas"], limit=total)
        counts: dict[str, int] = {}
        for meta in payload.get("metadatas") or []:
            if not meta:
                continue
            document_id = str(meta.get("document_id") or "")
            if document_id:
                counts[document_id] = counts.get(document_id, 0) + 1
        return counts

    def search(self, query: str, k: int = 5) -> list[dict]:
        cleaned = query.strip()
        if not cleaned or k < 1:
            return []
        with self._lock:
            total = self.collection.count()
            if total == 0:
                return []
            found = self.collection.query(
                query_texts=[cleaned],
                n_results=min(k, total),
                include=["documents", "metadatas", "distances"],
            )
        documents = (found.get("documents") or [[]])[0]
        metadatas = (found.get("metadatas") or [[]])[0]
        distances = (found.get("distances") or [[]])[0]
        space = "cosine"
        try:
            space = self.embedding.default_space()
        except Exception:
            space = "cosine"
        hits = []
        for document, meta, distance in zip(documents, metadatas, distances):
            meta = meta or {}
            dist = float(distance) if distance is not None else 1.0
            if space == "cosine":
                score = 1 - dist
            elif space == "ip":
                score = dist
            else:
                score = 1 / (1 + dist)
            hits.append(
                {
                    "document_id": str(meta.get("document_id") or ""),
                    "title": str(meta.get("title") or "Untitled"),
                    "source": str(meta.get("source") or ""),
                    "chunk_index": int(meta.get("chunk_index") or 0),
                    "excerpt": str(document),
                    "score": round(max(0.0, min(1.0, score)), 4),
                }
            )
        return hits


def get_store() -> MemoryStore:
    global _store
    with _store_guard:
        if _store is None:
            settings = get_settings()
            _store = MemoryStore(settings.chroma_path, settings.embedding_backend)
        return _store
