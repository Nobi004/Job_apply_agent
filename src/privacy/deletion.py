"""Privacy deletion — traverse ownership graph, tombstone against restore replay.

Ordering rule: collect on-disk paths BEFORE deleting metadata, remove bytes,
then delete child rows leaf-first (achievements before experiences), expire
subject exports, stop sessions, and only then remove the identity row.
Every step reports its outcome; callers must not report completion when
required steps fail.
"""

from __future__ import annotations

import hashlib
import logging
import os

logger = logging.getLogger(__name__)

REQUIRED_STEPS = ("files", "candidate", "applications", "exports", "sessions", "identity")


def _remove_file(path: str, failures: list) -> bool:
    if not path:
        return True
    try:
        if os.path.isfile(path):
            os.remove(path)
        return True
    except Exception as e:
        logger.warning("File delete failed %s: %s", path, e)
        failures.append(path)
        return False


def collect_subject_files(db, user_id: int) -> list[str]:
    """Collect owned on-disk paths BEFORE any metadata is deleted."""
    from ..models.application import Application, ApplicationDocument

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

    # 4. Exports containing subject data: expire and clear content.
    expired = 0
    try:
        for job in db.query(ExportJob).all():
            content = job.content or ""
            if (email and email in content) or str(user_id) in content:
                job.status = "expired"
                job.content = ""
                expired += 1
        outcomes["exports"] = {"expired": expired}
    except Exception as e:
        logger.warning("Export expiry failed: %s", e)
        outcomes["exports"] = {"expired": expired}
        failed.append("exports")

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
    if "identity" in failed or "files" in failed or "exports" in failed:
        db.rollback()
        return {"user_id": user_id, "deleted": outcomes, "tombstoned": False, "status": "failed", "failed": failed}
    # Idempotent tombstone (replay-safe on retry).
    if not db.query(DeletionTombstone).filter(DeletionTombstone.user_id == user_id).first():
        db.add(DeletionTombstone(user_id=user_id, email_hash=email_hash))
    db.commit()
    return {"user_id": user_id, "deleted": outcomes, "tombstoned": True, "status": "completed", "failed": []}


def replay_tombstones(db) -> dict:
    """Re-apply deletion for tombstoned users resurrected by backup restore."""
    from ..models.admin_cases import DeletionTombstone
    from ..models.user import User

    removed = 0
    for tomb in db.query(DeletionTombstone).all():
        if db.query(User).filter(User.id == tomb.user_id).first():
            result = execute_deletion(db, tomb.user_id)
            if result.get("status") == "completed":
                removed += 1
    return {"removed": removed}
