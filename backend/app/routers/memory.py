from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Document
from app.rag.store import get_store
from app.schemas import DocumentIn, DocumentOut, SearchIn, SearchOut
from app.services.library import create_document, delete_document, document_payload

router = APIRouter(tags=["memory"])


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(db: Session = Depends(get_db)):
    docs = db.query(Document).order_by(Document.created_at.desc()).all()
    return [document_payload(doc) for doc in docs]


@router.post("/documents", response_model=DocumentOut, status_code=201)
def add_document(body: DocumentIn, db: Session = Depends(get_db)):
    doc = create_document(
        db,
        get_store(),
        title=body.title,
        content=body.content,
        source=body.source or "upload",
    )
    return document_payload(doc)


@router.delete("/documents/{document_id}", status_code=204)
def remove_document(document_id: UUID, db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    delete_document(db, get_store(), doc)
    return Response(status_code=204)


@router.post("/memory/search", response_model=SearchOut)
def search_memory(body: SearchIn):
    hits = get_store().search(body.query, body.k)
    return {"hits": hits}
