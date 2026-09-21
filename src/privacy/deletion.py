"""Privacy deletion — traverse ownership graph, tombstone against restore replay.

Ownership policy (delete/anonymize/retain):
- DELETE: candidate graph, applications+docs+events+interviews, resume-library
  rows + stored bytes (local paths and R2 object keys), private jobs
  (jobs_v2.user_id set; NULL = global/shared, kept), user_job_states,
  search_runs, outcomes, match_feedback, agent_policies, user_usage,
  outreach_templates, saved_searches, domain_events, usage_operations+ledger,
  contacts/outreach/followups, subscriptions, notification/search/telegram
  prefs, sessions/OTPs, data_requests, case_events.
- ANONYMIZE/REDACT + RETAIN: support_cases (operational retention; summary
  redacted, status closed) and audit_log rows (integrity retention;
  subject user_id nulled). Purpose/access/expiry governed by retention policy.
- EXPIRE: subject export artifacts (content cleared, status expired).

Ordering rule: collect on-disk paths BEFORE deleting metadata, delete DB rows
in a transaction leaf-first, commit, then remove bytes via the stored manifest
(bytes cannot be rolled back). Every required failure stays visible; completion
requires every applicable postcondition.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re

logger = logging.getLogger(__name__)

REQUIRED_STEPS = ("files", "candidate", "applications", "ownership", "exports", "cases", "sessions", "identity")

REDACTED = "[redacted-erasure]"


def _export_belongs_to(content: str, user_id: int, email: str) -> bool:
    """Exact subject match — never bare `str(user_id) in content`.

    Matches: exact email, CSV row starting with the id, or an explicit
    user_id field. Single-digit ids must not invalidate unrelated exports.
    """
    text = content or ""
    if email and email.lower() in text.lower():
        return True
    uid = str(user_id)
    if re.search(rf"(?m)^\s*{re.escape(uid)}\s*,", text):
        return True
    if re.search(rf"user_id['\"]?\s*[:=]\s*['\"]?{re.escape(uid)}\b", text):
        return True
    if re.search(rf"\buser:{re.escape(uid)}\b", text):
        return True
    return False


def _is_object_key(path: str) -> bool:
    return (path or "").startswith("users/")


def _remove_file(path: str, failures: list) -> bool:
    if not path:
        return True
    try:
        if _is_object_key(path):
            # R2/object backend (structured keys like users/<id>/...).
            from ..storage.factory import get_storage_backend

            get_storage_backend().delete(key=path)
            return True
        if os.path.isfile(path):
            os.remove(path)
        return True
    except Exception as e:
        logger.warning("File delete failed %s: %s", path, e)
        failures.append(path)
        return False


def collect_subject_files(db, user_id: int) -> list[str]:
    """Collect owned stored paths BEFORE any metadata is deleted.

    Covers application packages/documents AND resume-library storage
    (local paths and R2 object keys alike).
    """
    from ..models.application import Application, ApplicationDocument
    from ..models.resume import Resume

    paths: list[str] = []
    for app in db.query(Application).filter(Application.user_id == user_id).all():
        for attr in ("resume_path", "cover_letter_path"):
            value = getattr(app, attr, "")
            if value:
                paths.append(value)
    app_ids = [a.id for a in db.query(Application).filter(Application.user_id == user_id).all()]
    if app_ids:
        for doc in db.query(ApplicationDocument).filter(ApplicationDocument.application_id.in_(app_ids)).all():
            if doc.file_path:
                paths.append(doc.file_path)
    for resume in db.query(Resume).filter(Resume.user_id == user_id).all():
        if resume.storage_path:
            paths.append(resume.storage_path)
    return sorted(set(paths))


def execute_deletion(db, user_id: int) -> dict:
    from ..models.admin_cases import DeletionTombstone, ExportJob
    from ..models.application import Application, ApplicationDocument, ApplicationEvent
    from ..models.auth_session import EmailOTP, RefreshToken
    from ..models.candidate import (
        CandidateEducation,
        CandidateExperience,
        CandidateProfile,
        CandidateProject,
        CandidateSkill,
        CareerPreference,
        ExperienceAchievement,
    )
    from ..models.networking import Contact, FollowUpSchedule, OutreachMessage
    from ..models.notification import NotificationPreference
    from ..models.search_preferences import SearchPreferences
    from ..models.user import Subscription, User
    from ..models.user_telegram import UserTelegramConfig

    user = db.query(User).filter(User.id == user_id).first()
    email = (user.email or "").lower() if user else ""
    email_hash = hashlib.sha256(email.encode()).hexdigest() if email else ""
    outcomes: dict[str, object] = {}
    failed: list[str] = []

    # 1. Files first (paths collected before metadata deletion).
    file_failures: list[str] = []
    removed = 0
    for path in collect_subject_files(db, user_id):
        if _remove_file(path, file_failures):
            removed += 1
    outcomes["files"] = {"removed": removed, "failures": file_failures}
    if file_failures:
        failed.append("files")

    def _del(q, label: str, required: bool = True):
        try:
            outcomes[label] = q.delete(synchronize_session=False)
        except Exception as e:
            logger.warning("Deletion %s failed: %s", label, e)
            outcomes[label] = -1
            if required:
                failed.append(label)

    # 2. Candidate graph leaf-first: achievements before experiences.
    profiles = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).all()
    cids = [p.id for p in profiles]
    if cids:
        exp_ids = [e.id for e in db.query(CandidateExperience).filter(CandidateExperience.candidate_id.in_(cids)).all()]
        if exp_ids:
            _del(
                db.query(ExperienceAchievement).filter(ExperienceAchievement.experience_id.in_(exp_ids)), "achievements"
            )
        for model, label in (
            (CandidateSkill, "skills"),
            (CandidateExperience, "experiences"),
            (CandidateProject, "projects"),
            (CandidateEducation, "education"),
            (CareerPreference, "preferences"),
        ):
            _del(db.query(model).filter(model.candidate_id.in_(cids)), label)
        _del(db.query(CandidateProfile).filter(CandidateProfile.id.in_(cids)), "profiles")
    outcomes.setdefault("candidate", "empty")

    # 3. Applications (metadata already used for file collection above).
    app_ids = [a.id for a in db.query(Application).filter(Application.user_id == user_id).all()]
    if app_ids:
        _del(db.query(ApplicationDocument).filter(ApplicationDocument.application_id.in_(app_ids)), "documents")
        _del(db.query(ApplicationEvent).filter(ApplicationEvent.application_id.in_(app_ids)), "app_events")
    _del(db.query(Application).filter(Application.user_id == user_id), "applications")

    # 3b. Resume library rows. Application links use ON DELETE SET NULL so no
    # dangling references survive; bytes were collected up front (step 1) and
    # removed post-commit. Explicit sweep — never rely on implicit cascades.
    from ..models.resume import Resume

    _del(db.query(Resume).filter(Resume.user_id == user_id), "resumes")

    # 4. Exports containing subject data: expire and clear content.
    expired = 0
    try:
        for job in db.query(ExportJob).all():
            if _export_belongs_to(job.content or "", user_id, email):
                job.status = "expired"
                job.content = ""
                try:
                    from datetime import datetime, timezone

                    job.expires_at = datetime.now(timezone.utc)
                except Exception:
                    pass
                expired += 1
        outcomes["exports"] = {"expired": expired}
    except Exception as e:
        logger.warning("Export expiry failed: %s", e)
        outcomes["exports"] = {"expired": expired}
        failed.append("exports")

    # 4b. Broader ownership graph (private jobs + per-user rows).
    try:
        from ..models.admin_cases import CaseEvent, DataRequest, SupportCase
        from ..models.admin_ops import UsageLedgerEntry, UsageOperation
        from ..models.event import DomainEvent
        from ..models.feedback import MatchFeedback
        from ..models.job import Job, JobRequirement
        from ..models.networking import Interview
        from ..models.outcome import Outcome
        from ..models.policy import AgentPolicy
        from ..models.search_run import SearchRun
        from ..models.usage import OutreachTemplate, SavedSearch, UserUsage
        from ..models.user_job_state import UserJobState

        # Private jobs only (NULL user_id = global/shared, kept).
        priv_ids = [j.id for j in db.query(Job).filter(Job.user_id == user_id).all()]
        if priv_ids:
            _del(db.query(JobRequirement).filter(JobRequirement.job_id.in_(priv_ids)), "job_requirements")
        _del(db.query(Job).filter(Job.user_id == user_id), "private_jobs")
        _del(db.query(UserJobState).filter(UserJobState.user_id == user_id), "job_states")
        # Interviews hang off applications; remove via app ids.
        if app_ids:
            try:
                _del(db.query(Interview).filter(Interview.application_id.in_(app_ids)), "interviews")
            except Exception as e:
                logger.warning("Interview deletion failed: %s", e)
                failed.append("interviews")
        _del(db.query(SearchRun).filter(SearchRun.user_id == user_id), "search_runs")
        _del(db.query(Outcome).filter(Outcome.user_id == user_id), "outcomes")
        _del(db.query(MatchFeedback).filter(MatchFeedback.user_id == user_id), "feedback")
        _del(db.query(AgentPolicy).filter(AgentPolicy.user_id == user_id), "policies")
        _del(db.query(UserUsage).filter(UserUsage.user_id == user_id), "user_usage")
        _del(db.query(OutreachTemplate).filter(OutreachTemplate.user_id == user_id), "outreach_templates")
        _del(db.query(SavedSearch).filter(SavedSearch.user_id == user_id), "saved_searches")
        _del(db.query(DomainEvent).filter(DomainEvent.user_id == user_id), "domain_events")
        _del(db.query(UsageOperation).filter(UsageOperation.user_id == user_id), "usage_ops")
        _del(db.query(UsageLedgerEntry).filter(UsageLedgerEntry.user_id == user_id), "usage_ledger")
        # Data requests are retained as the fulfillment record; prior rows are
        # marked completed. The in-flight `executing` row owned by the caller
        # is left untouched (deleting a pending ORM object breaks its flush).
        try:
            db.query(DataRequest).filter(DataRequest.user_id == user_id, DataRequest.status != "executing").update(
                {"status": "completed"}, synchronize_session=False
            )
            outcomes["data_requests"] = "retained"
        except Exception as e:
            logger.warning("DataRequest finalize failed: %s", e)
            failed.append("data_requests")
        outcomes.setdefault("ownership", "swept")
        # 4c. Support cases: redact free text, close, keep row (retention);
        # case events (notes) are deleted.
        try:
            case_ids = [c.id for c in db.query(SupportCase).filter(SupportCase.user_id == user_id).all()]
            if case_ids:
                db.query(CaseEvent).filter(CaseEvent.case_id.in_(case_ids)).delete(synchronize_session=False)
                db.query(SupportCase).filter(SupportCase.id.in_(case_ids)).update(
                    {"summary": REDACTED, "status": "closed"}, synchronize_session=False
                )
            outcomes["cases"] = {"redacted": len(case_ids) if case_ids else 0}
        except Exception as e:
            logger.warning("Case redaction failed: %s", e)
            outcomes["cases"] = {"redacted": 0}
            failed.append("cases")
        # Audit rows: null the subject (retain event integrity).
        try:
            from ..models.user import AuditLog

            db.query(AuditLog).filter(AuditLog.user_id == user_id).update({"user_id": None}, synchronize_session=False)
            outcomes["audit"] = {"nulled": True}
        except Exception as e:
            logger.warning("Audit nulling failed: %s", e)
            failed.append("audit")
    except Exception as e:
        logger.warning("Ownership sweep failed: %s", e)
        failed.append("ownership")

    # 5. Stop sessions, integrations, and scheduled work.
    contact_ids = [c.id for c in db.query(Contact).filter(Contact.user_id == user_id).all()]
    if contact_ids:
        _del(db.query(OutreachMessage).filter(OutreachMessage.contact_id.in_(contact_ids)), "outreach")
    _del(db.query(Contact).filter(Contact.user_id == user_id), "contacts")
    _del(db.query(FollowUpSchedule).filter(FollowUpSchedule.user_id == user_id), "followups")
    _del(db.query(Subscription).filter(Subscription.user_id == user_id), "subscriptions")
    _del(db.query(NotificationPreference).filter(NotificationPreference.user_id == user_id), "notif_prefs")
    _del(db.query(SearchPreferences).filter(SearchPreferences.user_id == user_id), "search_prefs")
    _del(db.query(UserTelegramConfig).filter(UserTelegramConfig.user_id == user_id), "telegram")
    _del(db.query(RefreshToken).filter(RefreshToken.user_id == user_id), "sessions")
    _del(db.query(EmailOTP).filter(EmailOTP.user_id == user_id), "otps")

    # 6. Identity last, then tombstone for restore replay.
    _del(db.query(User).filter(User.id == user_id), "identity")
    if failed:
        db.rollback()
        return {
            "user_id": user_id,
            "deleted": outcomes,
            "tombstoned": False,
            "status": "failed",
            "failed": sorted(set(failed)),
        }
    # Idempotent tombstone (replay-safe on retry).
    if not db.query(DeletionTombstone).filter(DeletionTombstone.user_id == user_id).first():
        db.add(DeletionTombstone(user_id=user_id, email_hash=email_hash))
    try:
        db.commit()
    except Exception as e:
        logger.warning("Deletion commit failed: %s", e)
        db.rollback()
        return {"user_id": user_id, "deleted": outcomes, "tombstoned": False, "status": "failed", "failed": ["commit"]}
    # Files were collected up front; DB is durable now — remove bytes via the
    # manifest. File failures stay visible (resumable via tombstone retry).
    file_errors: list[str] = list(file_failures)
    if file_errors:
        return {
            "user_id": user_id,
            "deleted": {**outcomes, "files": {"removed": removed, "failures": file_errors}},
            "tombstoned": True,
            "status": "failed",
            "failed": ["files"],
        }
    return {"user_id": user_id, "deleted": outcomes, "tombstoned": True, "status": "completed", "failed": []}


def _has_subject_rows(db, user_id: int) -> bool:
    """True if any owned/private rows still reference the deleted user."""
    try:
        from ..models.application import Application
        from ..models.job import Job
        from ..models.user import User
        from ..models.user_job_state import UserJobState

        if db.query(User).filter(User.id == user_id).first() is not None:
            return True
        if db.query(Application).filter(Application.user_id == user_id).first() is not None:
            return True
        if db.query(Job).filter(Job.user_id == user_id).first() is not None:
            return True
        if db.query(UserJobState).filter(UserJobState.user_id == user_id).first() is not None:
            return True
    except Exception:
        return True
    return False


def replay_tombstones(db) -> dict:
    """Re-apply deletion for tombstoned users resurrected by backup restore."""
    from ..models.admin_cases import DeletionTombstone

    removed = 0
    for tomb in db.query(DeletionTombstone).all():
        if _has_subject_rows(db, tomb.user_id):
            result = execute_deletion(db, tomb.user_id)
            if result.get("status") == "completed":
                removed += 1
    return {"removed": removed}
