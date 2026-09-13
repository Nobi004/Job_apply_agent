"""Resume library routes â€” upload, parse, manage role-targeted resumes."""

from __future__ import annotations

import hashlib
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...models.resume import Resume
from ...models.user import User
from ...resume.extraction import EmptyDocument, UnsupportedType, extract_text
from ...resume.parser import parse_resume_text
from ..deps import get_db, require_verified

router = APIRouter(prefix="/resumes", tags=["resumes"])

MAX_BYTES = 10 * 1024 * 1024
DATA_ROOT = Path("data") / "resumes"


class ResumeResponse(BaseModel):
    """Single resume with parsed preview."""

    model_config = {"from_attributes": True, "populate_by_name": True}

    id: int
    label: Optional[str] = None
    role_tag: Optional[str] = None
    original_filename: Optional[str] = None
    mime: Optional[str] = None
    parse_source: Optional[str] = None
    parsed_json: Optional[Dict[str, Any]] = Field(None, serialization_alias="parsed")
    ats_last_score: Optional[float] = None
    ats_checked_at: Optional[datetime] = None
    is_primary: Optional[bool] = None


def _llm_client():
    """Configured LLM client or None (offline-safe)."""
    provider = os.getenv("LLM_PROVIDER", "ollama")
    model = os.getenv("LLM_MODEL", "")
    key = os.getenv("LLM_API_KEY", "")
    try:
        if provider == "ollama":
            from ...ai.providers.ollama import OllamaClient

            return OllamaClient(model=model or "llama3.1")
        if provider == "openai" and key:
            from ...ai.providers.openai import OpenAIClient

            return OpenAIClient(model=model or "gpt-4o-mini", api_key=key)
        if provider == "anthropic" and key:
            from ...ai.providers.anthropic import AnthropicClient

            return AnthropicClient(api_key=key)
        if provider in ("litellm", "openrouter") and (key or os.getenv("OPENROUTER_API_KEY")):
            from ...ai.providers.litellm import LiteLLMClient

            return LiteLLMClient(api_key=key or os.getenv("OPENROUTER_API_KEY", ""))
    except Exception:
        return None
    return None


def _parse_best_effort(text: str) -> dict:
    """Parse with cloud LLM when configured, else local regex (never raises)."""
    try:
        client = _llm_client()
        if client is not None:
            return parse_resume_text(text, llm_client=client)
    except Exception:
        pass
    return parse_resume_text(text, engine="local")


def _get_owned(db: Session, user_id: int, resume_id: int) -> Resume:
    resume = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    return resume


@router.post("", response_model=ResumeResponse)
def upload_resume(
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    label: str = Form("Untitled"),
    role_tag: str = Form("general"),
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Upload a resume, parse it, and store it in the library."""
    raw = file.file.read()
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB limit")
    try:
        text = extract_text(file.filename or "upload", raw, file.content_type or "")
    except UnsupportedType as e:
        raise HTTPException(status_code=415, detail=str(e))
    except EmptyDocument as e:
        raise HTTPException(status_code=400, detail=str(e))

    digest = hashlib.sha256(raw).hexdigest()
    existing = db.query(Resume).filter(Resume.user_id == current_user.id, Resume.sha256 == digest).first()
    if existing:
        response.status_code = 200
        return existing

    ext = "." + (file.filename or "bin").rsplit(".", 1)[-1].lower()
    user_dir = DATA_ROOT / str(current_user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    storage_path = str(user_dir / f"{uuid.uuid4().hex}{ext}")
    Path(storage_path).write_bytes(raw)

    parsed = _parse_best_effort(text)
    resume = Resume(
        user_id=current_user.id,
        label=label,
        role_tag=role_tag,
        original_filename=file.filename,
        mime=file.content_type,
        storage_path=storage_path,
        sha256=digest,
        parsed_json=parsed,
        parse_source=parsed.get("parse_source", "local"),
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    response.status_code = 201
    return resume


@router.get("", response_model=List[ResumeResponse])
def list_resumes(
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """List the current user's resumes."""
    rows = db.query(Resume).filter(Resume.user_id == current_user.id).order_by(Resume.id).all()
    return rows


@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(
    resume_id: int,
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Get one resume with its parsed preview."""
    return _get_owned(db, current_user.id, resume_id)  # type: ignore[arg-type]


@router.delete("/{resume_id}", status_code=204)
def delete_resume(
    resume_id: int,
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Delete a resume and its stored file."""
    resume = _get_owned(db, current_user.id, resume_id)  # type: ignore[arg-type]
    try:
        Path(resume.storage_path).unlink(missing_ok=True)
    except OSError:
        pass
    db.delete(resume)
    db.commit()
    return None


@router.patch("/{resume_id}/primary", response_model=ResumeResponse)
def set_primary(
    resume_id: int,
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Mark a resume as primary (clears the old one)."""
    resume = _get_owned(db, current_user.id, resume_id)  # type: ignore[arg-type]
    db.query(Resume).filter(Resume.user_id == current_user.id).update({"is_primary": False})
    resume.is_primary = True  # type: ignore[assignment]
    db.commit()
    db.refresh(resume)
    return resume
