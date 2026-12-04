from contextlib import asynccontextmanager
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import time
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from database import Base, ChatHistory, engine, get_db
from llm_service import LLMConfigurationError, LLMProviderError, generate_answer

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_INDEX = BASE_DIR.parent / "frontend" / "index.html"
SYSTEM_PROMPT = "You are a helpful AI assistant."
MAX_HISTORY_MESSAGES = 20

logger = logging.getLogger("chatbot")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    _fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    _file = RotatingFileHandler(BASE_DIR / "chatbot.log", maxBytes=5_000_000, backupCount=2, encoding="utf-8")
    _file.setFormatter(_fmt)
    _stream = logging.StreamHandler()
    _stream.setFormatter(_fmt)
    logger.addHandler(_file)
    logger.addHandler(_stream)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="AI Chatbot", version="1.0.0", lifespan=lifespan)

raw_origins = os.getenv("ALLOWED_ORIGINS", "*").strip()
allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials="*" not in allowed_origins,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=128)
    message: str = Field(..., min_length=1, max_length=4000)

    @field_validator("session_id", "message")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty.")
        return stripped


class HealthResponse(BaseModel):
    status: Literal["healthy"]


class ChatResponse(BaseModel):
    success: bool
    session_id: str
    answer: str
    latency: float


class HistoryMessage(BaseModel):
    role: str
    message: str


class HistoryResponse(BaseModel):
    session_id: str
    messages: list[HistoryMessage]


class ClearHistoryResponse(BaseModel):
    success: bool


@app.get("/", include_in_schema=False)
def serve_frontend():
    if not FRONTEND_INDEX.is_file():
        raise HTTPException(status_code=404, detail="Frontend not found.")
    return FileResponse(FRONTEND_INDEX)


@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(status="healthy")


@app.get("/history/{session_id}", response_model=HistoryResponse)
def get_history(session_id: str, db: Session = Depends(get_db)):
    clean_id = session_id.strip()
    if not clean_id or len(clean_id) > 128:
        raise HTTPException(status_code=400, detail="Invalid session_id.")
    rows = (
        db.query(ChatHistory)
        .filter(ChatHistory.session_id == clean_id)
        .order_by(ChatHistory.id.asc())
        .all()
    )
    return HistoryResponse(
        session_id=clean_id,
        messages=[HistoryMessage(role=row.role, message=row.message) for row in rows],
    )


@app.delete("/history/{session_id}", response_model=ClearHistoryResponse)
def clear_history(session_id: str, db: Session = Depends(get_db)):
    clean_id = session_id.strip()
    if not clean_id or len(clean_id) > 128:
        raise HTTPException(status_code=400, detail="Invalid session_id.")
    try:
        db.query(ChatHistory).filter(ChatHistory.session_id == clean_id).delete()
        db.commit()
        return ClearHistoryResponse(success=True)
    except Exception:
        db.rollback()
        logger.exception("Failed to clear history for session_id=%s", clean_id)
        raise HTTPException(status_code=500, detail="Failed to clear chat history.")


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, db: Session = Depends(get_db)):
    start = time.perf_counter()
    try:
        recent = (
            db.query(ChatHistory)
            .filter(ChatHistory.session_id == req.session_id)
            .order_by(ChatHistory.id.desc())
            .limit(MAX_HISTORY_MESSAGES)
            .all()
        )
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend({"role": m.role, "content": m.message} for m in reversed(recent))
        messages.append({"role": "user", "content": req.message})

        answer = generate_answer(messages)

        db.add(ChatHistory(session_id=req.session_id, role="user", message=req.message))
        db.add(ChatHistory(session_id=req.session_id, role="assistant", message=answer))
        db.commit()

        latency = round(time.perf_counter() - start, 2)
        logger.info("session_id=%s | chars=%d | latency=%.2fs", req.session_id, len(req.message), latency)
        return ChatResponse(
            success=True,
            session_id=req.session_id,
            answer=answer,
            latency=latency,
        )

    except LLMConfigurationError as exc:
        db.rollback()
        logger.exception("LLM configuration error for session_id=%s", req.session_id)
        raise HTTPException(status_code=503, detail=str(exc))
    except LLMProviderError as exc:
        db.rollback()
        logger.exception("LLM provider error for session_id=%s", req.session_id)
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    except Exception:
        db.rollback()
        logger.exception("Chat request failed for session_id=%s", req.session_id)
        raise HTTPException(status_code=500, detail="Failed to generate response.")
