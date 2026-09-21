"""Quarantine enforcement — quarantined document versions block download/submit."""

from __future__ import annotations


def assert_not_quarantined(db, application_id: int, doc_type: str | None = None) -> None:
    """Raise 409 when a quarantined finding references this application/doc."""
    from fastapi import HTTPException

    from ..models.admin_tail import QualityFinding

    q = db.query(QualityFinding).filter(
        QualityFinding.application_id == application_id,
        QualityFinding.status == "quarantined",
    )
    if doc_type is not None:
        try:
            q = q.filter(QualityFinding.doc_type == doc_type)
        except Exception:
            pass
    row = None
    try:
        row = q.first()
    except Exception:
        # Pre-migration schema without the link columns: no enforcement data.
        return
    if row is not None:
        raise HTTPException(status_code=409, detail="Document version quarantined; resolve the quality finding first")
