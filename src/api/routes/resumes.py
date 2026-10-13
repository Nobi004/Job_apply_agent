"""Resume library routes Ã¢â‚¬â€ upload, parse, manage role-targeted resumes."""

from __future__ import annotations

import hashlib
import logging
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...config import get_resumes_dir, get_settings
from ...models.resume import Resume
from ...models.user import User
from ...resume.extraction import EmptyDocument, UnsupportedType, extract_text
from ...resume.parser import parse_resume_text
from ...storage.base import build_object_key
from ..deps import get_db, require_verified

router = APIRouter(prefix="/resumes", tags=["resumes"])

MAX_BYTES = 10 * 1024 * 1024
# Absolute, container-correct storage root (resolves under /app/data when
# WORKDIR=/app; never depends on the process CWD).
DATA_ROOT = get_resumes_dir()

logger = logging.getLogger(__name__)


class _TooLarge(Exception):
    """Raised when a streamed upload exceeds the size cap."""


def _read_limited(spooled, limit: int, chunk: int = 1024 * 1024) -> bytes:
    """Read a binary stream in chunks, aborting once `limit` is exceeded."""
    parts: List[bytes] = []
    total = 0
    while True:
        piece = spooled.read(chunk)
        if not piece:
            break
        total += len(piece)
        if total > limit:
            raise _TooLarge()
        parts.append(piece)
    return b"".join(parts)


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
    if os.getenv('FREE_DEMO') == 'true':
        return parse_resume_text(text, engine='local')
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


def _is_object_key(storage_path: str) -> bool:
    """R2 keys (users/...) vs legacy local filesystem paths."""
    return storage_path.startswith("users/")


def _load_resume_bytes(storage_path: str) -> bytes:
    """Load stored resume bytes from either backend. Raises FileNotFoundError if missing."""
    if _is_object_key(storage_path):
        from ...storage.factory import get_storage_backend

        return get_storage_backend().get(key=storage_path)
    return Path(storage_path).read_bytes()


class ResumeTextResponse(BaseModel):
    """Extracted plain text for a stored resume (for ATS scan reuse)."""

    id: int
    filename: Optional[str] = None
    text: str
    truncated: bool = False
    char_count: int = 0


def _delete_stored(storage_path: str) -> None:
    """Best-effort compensating delete for either backend. Never raises."""
    try:
        if _is_object_key(storage_path):
            from ...storage.factory import get_storage_backend

            get_storage_backend().delete(key=storage_path)
        else:
            Path(storage_path).unlink(missing_ok=True)
    except OSError:
        logger.warning("stored resume bytes could not be removed: %s", storage_path)
    except Exception:
        logger.warning("backend delete failed for: %s", storage_path)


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
    try:
        raw = _read_limited(file.file, MAX_BYTES)
    except _TooLarge:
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

    if os.getenv('FREE_DEMO') == 'true':
        import shutil
        if db.query(Resume).filter_by(user_id=current_user.id).count() >= 20:
            raise HTTPException(413, 'Free storage limit: keep at most 20 resumes. Remove an old resume before uploading another.')
        DATA_ROOT.mkdir(parents=True, exist_ok=True)
        user_bytes = sum(p.stat().st_size for p in (DATA_ROOT / str(current_user.id)).glob('*') if p.is_file())
        all_bytes = sum(p.stat().st_size for p in DATA_ROOT.rglob('*') if p.is_file())
        if user_bytes + len(raw) > 50 * 1024 * 1024 or all_bytes + len(raw) > 500 * 1024 * 1024:
            raise HTTPException(413, 'Free storage capacity reached. Remove an old resume; paid storage will not be enabled.')
        if shutil.disk_usage(DATA_ROOT).free < 50 * 1024 * 1024:
            raise HTTPException(507, 'Free hosting storage is nearly full. No paid storage will be provisioned.')

    ext = "." + (file.filename or "bin").rsplit(".", 1)[-1].lower()
    parsed = _parse_best_effort(text)
    base_kwargs = dict(
        user_id=current_user.id,
        label=label,
        role_tag=role_tag,
        original_filename=file.filename,
        mime=file.content_type,
        sha256=digest,
        parsed_json=parsed,
        parse_source=parsed.get("parse_source", "local"),
    )

    if os.getenv('FREE_DEMO') != 'true' and get_settings().storage_backend == "r2":
        # DEP-007: R2 path — put object first, commit metadata, compensating
        # delete on DB failure (mirrors the local promote/commit guarantee).
        from ...storage.factory import get_storage_backend

        backend = get_storage_backend()
        key = build_object_key(
            "resumes",
            current_user.id,  # type: ignore[arg-type]
            f"{uuid.uuid4().hex}{ext}",
        )
        backend.put(key=key, data=raw, content_type=file.content_type or "application/octet-stream")
        try:
            resume = Resume(storage_path=key, **base_kwargs)  # type: ignore[arg-type]
            db.add(resume)
            db.commit()
        except Exception:
            db.rollback()
            _delete_stored(key)
            raise
    else:
        user_dir = DATA_ROOT / str(current_user.id)
        user_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = user_dir / f"{uuid.uuid4().hex}{ext}.tmp"
        final_path = user_dir / f"{uuid.uuid4().hex}{ext}"
        tmp_path.write_bytes(raw)
        try:
            resume = Resume(storage_path=str(final_path), **base_kwargs)  # type: ignore[arg-type]
            db.add(resume)
            db.flush()
            promoted = False
            try:
                os.replace(tmp_path, final_path)
                promoted = True
                db.commit()
            except Exception:
                db.rollback()
                tmp_path.unlink(missing_ok=True)
                if promoted:
                    Path(final_path).unlink(missing_ok=True)
                raise
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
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


@router.get("/{resume_id}/text", response_model=ResumeTextResponse)
def get_resume_text(
    resume_id: int,
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Return extracted plain text for a library resume (feeds ATS scan page)."""
    resume = _get_owned(db, current_user.id, resume_id)  # type: ignore[arg-type]
    try:
        raw = _load_resume_bytes(resume.storage_path)  # type: ignore[arg-type]
    except (FileNotFoundError, OSError):
        raise HTTPException(status_code=404, detail="Resume file missing")
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    try:
        text = extract_text(str(resume.original_filename or "resume"), raw, str(resume.mime or ""))
    except (UnsupportedType, EmptyDocument) as e:
        raise HTTPException(status_code=400, detail=str(e))
    limit = 20000
    truncated = len(text) > limit
    if truncated:
        text = text[:limit]
    return ResumeTextResponse(
        id=resume.id,
        filename=resume.original_filename,
        text=text,
        truncated=truncated,
        char_count=len(text),
    )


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
    resume = _get_owned(db, current_user.id, resume_id)  # type: ignore[arg-type]  # type: ignore[arg-type]
    storage = resume.storage_path
    db.delete(resume)
    db.commit()
    _delete_stored(storage)  # type: ignore[arg-type]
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


class ResumeImportSelection(BaseModel):
    """Explicit per-section import selection for confirm-import."""

    skills: List[str] = []
    experience: List[Dict[str, Any]] = []
    education: List[Dict[str, Any]] = []
    projects: List[Dict[str, Any]] = []
    import_summary: bool = False


class ConfirmRequest(BaseModel):
    """Fields from the parsed preview the user confirmed for import."""

    fields: ResumeImportSelection = ResumeImportSelection()
    mark_primary: bool = False


def _candidate_for_user(db: Session, user: User):
    """Get or create the candidate profile row for the user."""
    from ...models.candidate import CandidateProfile

    profile = db.query(CandidateProfile).filter_by(user_id=user.id).first()
    if profile is None:
        profile = CandidateProfile(user_id=user.id, name=user.username, email=user.email)
        db.add(profile)
        db.flush()
    return profile


@router.post("/{resume_id}/confirm")
def confirm_import(
    resume_id: int,
    data: ConfirmRequest,
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Merge confirmed parsed fields into the profile (rejections discarded)."""
    from ...candidate.evidence_store import EvidenceStore

    resume = _get_owned(db, current_user.id, resume_id)  # type: ignore[arg-type]
    profile = _candidate_for_user(db, current_user)
    store = EvidenceStore(db)
    merged: Dict[str, int] = {}

    skills = [s for s in data.fields.skills if isinstance(s, str) and s.strip()]
    if skills:
        existing = {n.lower() for n in store.get_skill_names(profile.id)}
        count = 0
        for name in skills:
            if name.lower() in existing:
                continue
            store.add_skill(profile.id, name.strip(), truth_level="USER_PROVIDED")
            existing.add(name.lower())
            count += 1
        merged["skills"] = count

    for key, adder in (
        ("experience", _merge_experience),
        ("education", _merge_education),
        ("projects", _merge_projects),
    ):
        items = [i for i in getattr(data.fields, key) if isinstance(i, dict)]
        if items:
            merged[key] = adder(store, profile.id, items)

    parsed = resume.parsed_json
    summary = parsed.get("summary") if isinstance(parsed, dict) else None
    if data.fields.import_summary and summary:
        profile.summary = summary  # type: ignore[assignment]

    if data.mark_primary:
        db.query(Resume).filter(Resume.user_id == current_user.id).update({"is_primary": False})
        resume.is_primary = True  # type: ignore[assignment]
    db.commit()
    return {"merged": merged, "resume_id": resume.id}


def _merge_experience(store, candidate_id: int, items: list) -> int:
    """Add experience entries missing by (title, company)."""
    current = {(e.role or "").lower() for e in store.get_experiences(candidate_id)}
    companies = {(e.company or "").lower() for e in store.get_experiences(candidate_id)}
    count = 0
    for item in items:
        title, company = str(item.get("title", "")), str(item.get("company", ""))
        if not title or not company:
            continue
        if title.lower() in current and company.lower() in companies:
            continue
        store.add_experience(
            candidate_id,
            company=company,
            role=title,
            location=item.get("location"),
            start_date=item.get("start_date"),
            end_date=item.get("end_date"),
            description=item.get("description"),
            truth_level="USER_PROVIDED",
        )
        current.add(title.lower())
        companies.add(company.lower())
        count += 1
    return count


def _merge_education(store, candidate_id: int, items: list) -> int:
    """Add education entries missing by (institution, degree)."""
    current = {((e.institution or "").lower(), (e.degree or "").lower()) for e in store.get_education(candidate_id)}
    count = 0
    for item in items:
        institution, degree = str(item.get("institution", "")), str(item.get("degree", ""))
        if not institution or not degree:
            continue
        if (institution.lower(), degree.lower()) in current:
            continue
        store.add_education(
            candidate_id,
            institution=institution,
            degree=degree,
            field=item.get("field"),
            graduation_year=item.get("graduation_year"),
            truth_level="USER_PROVIDED",
        )
        current.add((institution.lower(), degree.lower()))
        count += 1
    return count


def _merge_projects(store, candidate_id: int, items: list) -> int:
    """Add projects missing by name."""
    current = {(p.name or "").lower() for p in store.get_projects(candidate_id)}
    count = 0
    for item in items:
        name = str(item.get("name", ""))
        if not name or name.lower() in current:
            continue
        store.add_project(
            candidate_id,
            name=name,
            description=item.get("description"),
            url=item.get("url"),
            technologies=item.get("technologies"),
            metrics=item.get("metrics"),
            truth_level="USER_PROVIDED",
        )
        current.add(name.lower())
        count += 1
    return count
