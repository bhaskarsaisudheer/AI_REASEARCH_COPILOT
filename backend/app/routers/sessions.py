import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agents.orchestrator import sse, stream_run
from app.database import SessionLocal, get_db
from app.models import Message, ResearchSession
from app.rag.store import get_store
from app.schemas import MessageOut, RunIn, SessionCreate, SessionOut

logger = logging.getLogger("copilot.api")
router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("", response_model=list[SessionOut])
def list_sessions(db: Session = Depends(get_db)):
    return db.query(ResearchSession).order_by(ResearchSession.updated_at.desc()).all()


@router.post("", response_model=SessionOut, status_code=201)
def create_session(body: SessionCreate, db: Session = Depends(get_db)):
    session = ResearchSession(title=body.title)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: UUID, db: Session = Depends(get_db)):
    session = db.get(ResearchSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.delete("/{session_id}", status_code=204)
def delete_session(session_id: UUID, db: Session = Depends(get_db)):
    session = db.get(ResearchSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    db.delete(session)
    db.commit()
    return Response(status_code=204)


@router.get("/{session_id}/messages", response_model=list[MessageOut])
def list_messages(session_id: UUID, db: Session = Depends(get_db)):
    session = db.get(ResearchSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return (
        db.query(Message)
        .filter(Message.session_id == session_id)
        .order_by(Message.created_at.asc())
        .all()
    )


@router.post("/{session_id}/run")
async def run_session(session_id: UUID, body: RunIn):
    db = SessionLocal()
    try:
        exists = db.get(ResearchSession, session_id)
    finally:
        db.close()
    if exists is None:
        raise HTTPException(status_code=404, detail="Session not found")

    async def events():
        session_db = SessionLocal()
        try:
            session = session_db.get(ResearchSession, session_id)
            if session is None:
                yield sse("error", {"detail": "Session not found"})
                return
            async for chunk in stream_run(session_db, get_store(), session, body.content):
                yield chunk
        except Exception as exc:
            logger.exception("run failed")
            detail = str(exc).strip() or "The run failed."
            yield sse("error", {"detail": detail[:800]})
        finally:
            session_db.close()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
