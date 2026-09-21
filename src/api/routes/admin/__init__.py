"""Admin API v1 — sprint reads + durable commands/approvals + usage ledger."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ....admin.audit import audit_event
from ....admin.policies import can, mask_email, principal_perms
from ....admin.sessions import mint_session, revoke_session, verify_session_token
from ....auth import verify_password
from ....models.admin import AdminPrincipal, AdminSession
from ....models.admin_ops import AdminCommand, ApprovalDecision, UsageLedgerEntry, UsageOperation
from ....models.application import Application
from ....models.search_run import SearchRun
from ....models.user import AuditLog, User
from ...deps import get_db

router = APIRouter(prefix="/api/admin/v1", tags=["admin"])

COMMAND_PERMS = {
    "usage.compensate": "usage.compensate",
}
AUTO_APPROVE_CAP = {"usage.compensate": 5}
MAX_COMPENSATE_UNITS = 100
APPROVAL_TTL_HOURS = 24
COMPENSABLE_METERS = {"resume.generated", "cover_letter.generated", "ats.scan_completed", "search.completed"}


def _payload_hash(target: dict, payload: dict) -> str:
    raw = json.dumps({"target": target, "payload": payload}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def get_staff(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Staff session required")
    row = verify_session_token(db, authorization.replace("Bearer ", ""))
    if not row:
        raise HTTPException(status_code=401, detail="Staff session required")
    principal = db.query(AdminPrincipal).filter(AdminPrincipal.id == row.principal_id).first()
    if not principal or not principal.is_active:
        raise HTTPException(status_code=401, detail="Staff session required")
    return principal


def get_staff_session(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    """Resolve (principal, session row) through the single verified sid path."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Staff session required")
    row = verify_session_token(db, authorization.replace("Bearer ", ""))
    if not row:
        raise HTTPException(status_code=401, detail="Staff session required")
    principal = db.query(AdminPrincipal).filter(AdminPrincipal.id == row.principal_id).first()
    if not principal or not principal.is_active:
        raise HTTPException(status_code=401, detail="Staff session required")
    return principal, row


def _step_up_fresh(row) -> bool:
    ts = getattr(row, "step_up_at", None)
    if not ts:
        return False
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - ts).total_seconds() < 300  # type: ignore[no-any-return]


def _need(principal, perm: str):
    if not can(principal, perm):
        raise HTTPException(status_code=403, detail="Insufficient permission")


class StaffLogin(BaseModel):
    email: str
    password: str
    totp_code: str = ""


@router.post("/auth/login")
def staff_login(data: StaffLogin, request: Request, response: Response, db: Session = Depends(get_db)):
    """Staff login. No provisioning here: staff are enrolled only via the
    audited CLI (scripts/provision_staff.py). Unknown emails always 401."""
    email = data.email.strip().lower()
    principal = db.query(AdminPrincipal).filter(AdminPrincipal.email == email).first()
    if principal is None:
        raise HTTPException(status_code=401, detail="Invalid staff credentials")
    if not principal.is_active or not verify_password(data.password, principal.hashed_password):  # type: ignore[arg-type]
        raise HTTPException(status_code=401, detail="Invalid staff credentials")
    if getattr(principal, "totp_enabled", False):
        from ....admin.totp import verify as verify_totp

        if not verify_totp(principal.totp_secret or "", data.totp_code or ""):  # type: ignore[arg-type]
            raise HTTPException(status_code=401, detail="MFA code required")
    ip = request.client.host if request.client else ""
    token = mint_session(db, principal.id, ip=ip)  # type: ignore[arg-type]
    response.set_cookie(
        "careeros_admin",
        token,
        max_age=8 * 3600,
        httponly=True,
        secure=os.getenv("ENVIRONMENT", "development") == "production",
        samesite="lax",
        path="/api/admin",
    )
    return {"access_token": token, "token_type": "bearer"}


@router.post("/auth/logout")
def staff_logout(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if authorization and authorization.startswith("Bearer "):
        row = verify_session_token(db, authorization.replace("Bearer ", ""))
        if row:
            audit_event(
                db,
                staff_id=row.principal_id,
                subject_user_id=None,
                action="admin.logout",
                resource="staff-session",
                resource_id=str(row.id),
                result="revoked",
            )
        revoke_session(db, authorization.replace("Bearer ", ""))
    return {"detail": "Logged out"}


class MfaEnable(BaseModel):
    code: str


@router.post("/auth/mfa/setup")
def mfa_setup(
    session=Depends(get_staff_session),
    db: Session = Depends(get_db),
):
    """Start MFA enrollment/replacement. Requires fresh step-up; the active
    factor keeps working until the pending secret is verified via enable."""
    import hashlib as _hl
    import secrets as _secrets

    from ....admin.totp import new_secret, otpauth_url
    from ....models.admin import AdminRecoveryCode

    staff, row = session
    if not _step_up_fresh(row):
        raise HTTPException(status_code=428, detail="Step-up authentication required")
    principal = db.query(AdminPrincipal).filter(AdminPrincipal.id == staff.id).first()
    secret = new_secret()
    principal.pending_totp_secret = secret  # type: ignore[assignment, union-attr]
    db.query(AdminRecoveryCode).filter(AdminRecoveryCode.principal_id == principal.id).delete()  # type: ignore[union-attr]
    codes: list[str] = []
    for _ in range(10):
        code = f"{_secrets.randbelow(1_000_000_000):09d}"[:8]
        codes.append(code)
        db.add(AdminRecoveryCode(principal_id=principal.id, code_hash=_hl.sha256(code.encode()).hexdigest()))  # type: ignore[union-attr]
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.mfa_setup",
        resource="staff",
        resource_id=str(staff.id),
        result="pending-secret",
    )
    db.commit()
    return {"secret": secret, "otpauth_url": otpauth_url(secret, principal.email), "recovery_codes": codes}  # type: ignore[arg-type, union-attr]


@router.post("/auth/mfa/enable")
def mfa_enable(data: MfaEnable, session=Depends(get_staff_session), db: Session = Depends(get_db)):
    """Verify the pending secret; only then does it become the active factor."""
    from ....admin.totp import verify as verify_totp

    staff, current = session
    principal = db.query(AdminPrincipal).filter(AdminPrincipal.id == staff.id).first()
    pending = getattr(principal, "pending_totp_secret", "") or ""
    if not pending or not verify_totp(pending, data.code or ""):
        raise HTTPException(status_code=400, detail="Invalid code")
    principal.totp_secret = pending  # type: ignore[assignment, union-attr]
    principal.pending_totp_secret = ""  # type: ignore[assignment, union-attr]
    principal.totp_enabled = True  # type: ignore[assignment, union-attr]
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.mfa_enabled",
        resource="staff",
        resource_id=str(staff.id),
        result="totp",
    )
    # Rotate: revoke every other session; the enrolling session stays valid.
    db.query(AdminSession).filter(
        AdminSession.principal_id == principal.id,  # type: ignore[union-attr]
        AdminSession.id != current.id,
        AdminSession.revoked_at.is_(None),
    ).update({AdminSession.revoked_at: datetime.now(timezone.utc)}, synchronize_session=False)
    db.commit()
    return {"detail": "MFA enabled"}


class MfaRecover(BaseModel):
    email: str
    password: str
    recovery_code: str


@router.post("/auth/mfa/recover")
def mfa_recover(data: MfaRecover, db: Session = Depends(get_db)):
    import hashlib as _hl

    from ....models.admin import AdminRecoveryCode

    principal = db.query(AdminPrincipal).filter(AdminPrincipal.email == data.email.strip().lower()).first()
    if not principal or not verify_password(data.password, principal.hashed_password):  # type: ignore[arg-type]
        raise HTTPException(status_code=401, detail="Invalid credentials")
    row = (
        db.query(AdminRecoveryCode)
        .filter(
            AdminRecoveryCode.principal_id == principal.id,
            AdminRecoveryCode.code_hash == _hl.sha256(data.recovery_code.encode()).hexdigest(),
            AdminRecoveryCode.used_at.is_(None),
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=401, detail="Invalid recovery code")
    row.used_at = datetime.now(timezone.utc)  # type: ignore[assignment]
    principal.totp_enabled = False  # type: ignore[assignment]
    principal.totp_secret = ""  # type: ignore[assignment]
    principal.pending_totp_secret = ""  # type: ignore[assignment]
    audit_event(
        db,
        staff_id=principal.id,  # type: ignore[arg-type]
        subject_user_id=None,
        action="admin.mfa_recovered",
        resource="staff",
        resource_id=str(principal.id),
        result="sessions-revoked",
    )
    # Recovery may indicate compromise: revoke every staff session.
    db.query(AdminSession).filter(
        AdminSession.principal_id == principal.id,
        AdminSession.revoked_at.is_(None),
    ).update({AdminSession.revoked_at: datetime.now(timezone.utc)}, synchronize_session=False)
    db.commit()
    return {"detail": "MFA reset; re-enroll a new device"}


class StepUp(BaseModel):
    password: str = ""
    totp_code: str = ""
    recovery_code: str = ""


@router.post("/auth/step-up")
def step_up(data: StepUp, session=Depends(get_staff_session), db: Session = Depends(get_db)):
    """Re-authenticate the current session. Password is always required; an
    MFA/recovery second factor is additionally required when enrolled.
    Updates step_up_at on the verified session row itself."""
    import hashlib as _hl

    from ....admin.totp import verify as verify_totp
    from ....models.admin import AdminRecoveryCode

    staff, row = session
    if not data.password or not verify_password(data.password, staff.hashed_password):
        raise HTTPException(status_code=401, detail="Step-up failed")
    if getattr(staff, "totp_enabled", False):
        ok = verify_totp(staff.totp_secret or "", data.totp_code or "")
        if not ok and data.recovery_code:
            recovery = (
                db.query(AdminRecoveryCode)
                .filter(
                    AdminRecoveryCode.principal_id == staff.id,
                    AdminRecoveryCode.code_hash == _hl.sha256(data.recovery_code.encode()).hexdigest(),
                    AdminRecoveryCode.used_at.is_(None),
                )
                .first()
            )
            if recovery:
                recovery.used_at = datetime.now(timezone.utc)  # type: ignore[assignment]
                db.commit()
                ok = True
        if not ok:
            raise HTTPException(status_code=401, detail="Step-up MFA required")
    row.step_up_at = datetime.now(timezone.utc)
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.step_up",
        resource="staff-session",
        resource_id=str(row.id),
        result="ok",
    )
    db.commit()
    return {"detail": "Stepped up"}


class RevealIn(BaseModel):
    fields: list[str] = []


@router.post("/users/{user_id}/reveal")
def reveal_user(user_id: int, data: RevealIn, session=Depends(get_staff_session), db: Session = Depends(get_db)):
    staff, row = session
    _need(staff, "users.read_contact")
    if not _step_up_fresh(row):
        raise HTTPException(status_code=428, detail="Step-up authentication required")
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    out: dict = {}
    if "email" in data.fields:
        out["email"] = u.email
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=user_id,
        action="admin.reveal",
        resource="user",
        resource_id=str(user_id),
        reason=",".join(data.fields),
        result="ok",
    )
    db.commit()
    return out


@router.post("/staff/sessions/{session_id}/revoke")
def revoke_staff_session(session_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    _need(staff, "staff.revoke")
    row = db.query(AdminSession).filter(AdminSession.id == session_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")
    row.revoked_at = datetime.now(timezone.utc)  # type: ignore[assignment]
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.session_revoked",
        resource="staff-session",
        resource_id=str(session_id),
        result="revoked",
    )
    db.commit()
    return {"detail": "Session revoked"}


@router.get("/users")
def admin_list_users(
    limit: int = Query(20, ge=1, le=100),
    cursor: int = Query(0, ge=0),
    staff=Depends(get_staff),
    db: Session = Depends(get_db),
):
    _need(staff, "users.read_basic")
    q = db.query(User).filter(User.id > cursor).order_by(User.id.asc()).limit(limit + 1)
    rows = q.all()
    items = [
        {
            "id": u.id,
            "username": u.username,
            "email_masked": mask_email(u.email or ""),  # type: ignore[arg-type]
            "is_active": u.is_active,
            "email_verified": bool(u.email_verified_at),
        }
        for u in rows[:limit]
    ]
    next_cursor = rows[limit - 1].id if len(rows) > limit else None
    return {
        "items": items,
        "next_cursor": next_cursor,
        "as_of": datetime.now(timezone.utc).isoformat(),
        "redacted": ["email", "password_hash", "tokens"],
    }


@router.get("/users/{user_id}/overview")
def admin_user_overview(user_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    _need(staff, "users.read_basic")
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    apps = db.query(Application).filter(Application.user_id == user_id).count()
    runs = db.query(SearchRun).filter(SearchRun.user_id == user_id).order_by(SearchRun.id.desc()).limit(5).all()
    return {
        "id": u.id,
        "username": u.username,
        "email_masked": mask_email(u.email or ""),  # type: ignore[arg-type]
        "is_active": u.is_active,
        "email_verified": bool(u.email_verified_at),
        "applications": apps,
        "recent_runs": [{"id": r.id, "status": str(getattr(r, "status", ""))} for r in runs],
        "redacted": ["email", "resume_body", "tokens"],
    }


@router.get("/users/{user_id}/effective-access")
def admin_effective_access(user_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    """Same evaluator the customer execution paths use — never a parallel copy."""
    from ....entitlements import evaluate

    _need(staff, "users.read_basic")
    if not db.query(User).filter(User.id == user_id).first():
        raise HTTPException(status_code=404, detail="User not found")
    features = [evaluate(db, user_id, "resume.generated"), evaluate(db, user_id, "cover_letter.generated")]
    return {"user_id": user_id, "features": features}


@router.get("/search-runs/{run_id}")
def admin_search_run(run_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    _need(staff, "search_runs.inspect")
    r = db.query(SearchRun).filter(SearchRun.id == run_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Run not found")
    matched = int(getattr(r, "jobs_matched", 0) or 0)
    finding = "ok" if matched > 0 else "no_eligible_jobs"
    return {
        "id": r.id,
        "user_id": getattr(r, "user_id", None),
        "status": str(getattr(r, "status", "")),
        "discovered": int(getattr(r, "jobs_discovered", 0) or 0),
        "matched": matched,
        "why": finding,
        "hint": "Inspect source outcomes, history exclusion, and preference conflicts" if matched == 0 else "",
    }


def _audit_details(row) -> dict:
    try:
        return json.loads(row.details or "{}")  # type: ignore[no-any-return]
    except Exception:
        return {}


@router.get("/audit-events")
def admin_audit_events(
    limit: int = Query(50, ge=1, le=200),
    actor: str | None = None,
    action: str | None = None,
    subject: int | None = None,
    staff=Depends(get_staff),
    db: Session = Depends(get_db),
):
    _need(staff, "audit.read")
    # Over-fetch past the limit so the actor/subject filters apply BEFORE
    # pagination instead of slicing the history first and filtering after.
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(max(limit * 5, limit)).all()
    items = []
    for a in rows:
        d = _audit_details(a)
        entry = {
            "id": a.id,
            "user_id": a.user_id,
            "actor": d.get("actor", ""),
            "action": a.action,
            "resource": getattr(a, "resource", ""),
            "resource_id": getattr(a, "resource_id", ""),
            "reason": d.get("reason", ""),
            "result": d.get("result", ""),
            "ip": a.ip_address,
            "at": str(getattr(a, "created_at", "")),
        }
        if actor is not None and entry["actor"] != actor:
            continue
        if action is not None and entry["action"] != action:
            continue
        if subject is not None and entry["user_id"] != subject:
            continue
        items.append(entry)
        if len(items) >= limit:
            break
    return {"items": items, "count": len(items)}


class CommandIn(BaseModel):
    command_type: str
    target: dict = {}
    payload: dict = {}
    reason_code: str = ""
    case_id: str = ""
    expected_version: int = 0
    idempotency_key: str


def _ledger_version(db: Session, user_id: int, meter: str) -> int:
    return (
        db.query(UsageLedgerEntry).filter(UsageLedgerEntry.user_id == user_id, UsageLedgerEntry.meter == meter).count()
    )


def _execute_command_flush(db: Session, cmd: AdminCommand, staff) -> dict:
    """Stage a DB-local effect with flush only — caller commits atomically
    with the status transition and audit row. Never commits independently."""
    if cmd.command_type == "usage.compensate":
        units = int((json.loads(cmd.payload_json) or {}).get("units", 1))  # type: ignore[arg-type]
        target = json.loads(cmd.target_json) or {}  # type: ignore[arg-type]
        user_id = int(target.get("user_id", 0))
        meter = str((json.loads(cmd.payload_json) or {}).get("meter", "resume.generated"))  # type: ignore[arg-type]
        # Actor-scoped dedup: command uniqueness is (requester, key), so the
        # effect key carries the requester too.
        op_key = f"compensate:{cmd.requester_id}:{cmd.idempotency_key}"
        op = UsageOperation(user_id=user_id, meter=meter, operation_key=op_key, status="compensated", units=units)
        db.add(op)
        try:
            db.flush()
        except Exception:
            raise HTTPException(status_code=409, detail="Compensation already applied for this key")
        db.add(
            UsageLedgerEntry(
                operation_id=op.id,
                user_id=user_id,
                meter=meter,
                delta=units,
                entry_type="compensate",
                reason=cmd.reason_code,  # type: ignore[arg-type]
                actor=f"staff:{staff.id}",
            )
        )
        db.flush()
        return {"compensated_units": units, "user_id": user_id}
    raise HTTPException(status_code=501, detail=f"Command type has no execution handler: {cmd.command_type}")


def _execute_command(db: Session, cmd: AdminCommand, staff) -> dict:
    """Legacy entry point (flush-only since A4). Prefer _execute_command_flush."""
    return _execute_command_flush(db, cmd, staff)


def _validate_compensate(
    db: Session, target: dict, payload: dict, expected_version: int | None, enforce_version: bool = False
) -> int:
    """Typed validation for usage.compensate. Returns units. Raises 422/409."""
    try:
        units = int((payload or {}).get("units", 1))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="units must be an integer")
    if units < 1 or units > MAX_COMPENSATE_UNITS:
        raise HTTPException(status_code=422, detail=f"units must be 1..{MAX_COMPENSATE_UNITS}")
    meter = str((payload or {}).get("meter", "resume.generated"))
    if meter not in COMPENSABLE_METERS:
        raise HTTPException(status_code=422, detail=f"Unknown meter: {meter}")
    try:
        user_id = int((target or {}).get("user_id", 0))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="target.user_id must be an integer")
    if user_id <= 0 or not db.query(User).filter(User.id == user_id).first():
        raise HTTPException(status_code=422, detail="Unknown target user")
    if enforce_version:
        # Execution always enforces, even when the pinned version is 0
        # (empty ledger at creation). Version zero is meaningful, not a bypass.
        current = _ledger_version(db, user_id, meter)
        if int(expected_version or 0) != current:
            raise HTTPException(status_code=409, detail="Stale expected_version; refresh the preview")
    elif expected_version:
        current = _ledger_version(db, user_id, meter)
        if int(expected_version) != current:
            raise HTTPException(status_code=409, detail="Stale expected_version; refresh the preview")
    return units


def _claim_status(db: Session, cmd_id: int, from_status: str, to_status: str) -> bool:
    """Atomic status transition. True iff this caller won the claim."""
    updated = (
        db.query(AdminCommand)
        .filter(AdminCommand.id == cmd_id, AdminCommand.status == from_status)
        .update({AdminCommand.status: to_status}, synchronize_session=False)
    )
    db.commit()
    return updated == 1


def _claim_status_flush(db: Session, cmd_id: int, from_status: str, to_status: str) -> bool:
    """Same predicate claim without committing — for atomic multi-row commits."""
    updated = (
        db.query(AdminCommand)
        .filter(AdminCommand.id == cmd_id, AdminCommand.status == from_status)
        .update({AdminCommand.status: to_status}, synchronize_session="fetch")
    )
    db.flush()
    return updated == 1


def _run_command_atomically(db: Session, cmd: AdminCommand, staff, audit_action: str) -> dict:
    """Claim→validate→effect→audit→status in ONE commit.

    Audit failure rolls back the staged effect so a failed command never
    leaves a committed compensation behind. Returns the effect result.
    """
    target = json.loads(str(cmd.target_json or "{}")) or {}
    payload = json.loads(str(cmd.payload_json or "{}")) or {}
    # Revalidate at execution: stale previews/approvals are rejected.
    _validate_compensate(db, target, payload, int(cmd.expected_version or 0), enforce_version=True)
    result = _execute_command_flush(db, cmd, staff)
    cmd.status = "executed"  # type: ignore[assignment]
    cmd.result_json = json.dumps(result)  # type: ignore[assignment]
    db.flush()
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=int(target.get("user_id", 0)) or None,
        action=audit_action,
        resource="command",
        resource_id=str(cmd.id),
        reason=cmd.reason_code,  # type: ignore[arg-type]
        result="executed",
    )
    db.flush()
    return result


@router.post("/commands/preview")
def preview_command(data: CommandIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    if data.command_type not in COMMAND_PERMS:
        raise HTTPException(status_code=422, detail="Unknown command type")
    _need(staff, COMMAND_PERMS[data.command_type])
    units = _validate_compensate(db, data.target, data.payload, data.expected_version)
    approval_required = units > AUTO_APPROVE_CAP.get(data.command_type, 0)
    return {
        "command_type": data.command_type,
        "effect": {"units": units, "target": data.target},
        "approval_required": approval_required,
        "payload_hash": _payload_hash(data.target, data.payload),
    }


@router.post("/commands", status_code=202)
def create_command(data: CommandIn, staff_session=Depends(get_staff_session), db: Session = Depends(get_db)):
    from sqlalchemy.exc import IntegrityError

    staff, row = staff_session
    if data.command_type not in COMMAND_PERMS:
        raise HTTPException(status_code=422, detail="Unknown command type")
    _need(staff, COMMAND_PERMS[data.command_type])
    if not _step_up_fresh(row):
        raise HTTPException(status_code=428, detail="Step-up authentication required")
    units = _validate_compensate(db, data.target, data.payload, data.expected_version)
    phash = _payload_hash(data.target, data.payload)
    # Version zero is meaningful: pin the current ledger version so later
    # execution can detect intervening usage instead of bypassing the check.
    _meter0 = str((data.payload or {}).get("meter", "resume.generated"))
    _uid0 = int((data.target or {}).get("user_id", 0) or 0)
    _pinned = data.expected_version or _ledger_version(db, _uid0, _meter0)
    cmd = AdminCommand(
        command_type=data.command_type,
        target_json=json.dumps(data.target),
        payload_json=json.dumps(data.payload),
        payload_hash=phash,
        reason_code=data.reason_code,
        case_id=data.case_id,
        expected_version=_pinned,
        idempotency_key=data.idempotency_key,
        requester_id=staff.id,
        status="pending" if units > AUTO_APPROVE_CAP.get(data.command_type, 0) else "approved",
    )
    db.add(cmd)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = (
            db.query(AdminCommand)
            .filter(AdminCommand.idempotency_key == data.idempotency_key, AdminCommand.requester_id == staff.id)
            .first()
        )
        if existing and existing.payload_hash != phash:
            raise HTTPException(status_code=409, detail="Idempotency conflict: payload changed")
        if existing:
            # Replaying a finished command returns its recorded outcome;
            # only in-flight duplicates conflict.
            if existing.status in ("executed", "failed", "rejected"):
                return {"id": existing.id, "status": existing.status}
            raise HTTPException(status_code=409, detail="Command already in flight")
        raise HTTPException(status_code=409, detail="Duplicate command")
    db.refresh(cmd)
    if cmd.status == "approved":
        if not _claim_status(db, cmd.id, "approved", "executing"):  # type: ignore[arg-type]
            raise HTTPException(status_code=409, detail="Command already claimed")
        db.refresh(cmd)
        try:
            _run_command_atomically(db, cmd, staff, "admin.command_created")
            db.commit()
        except HTTPException:
            db.rollback()
            # Re-fetch in a fresh transaction to record a truthful outcome
            # without resurrecting the rolled-back effect.
            fresh = db.query(AdminCommand).filter(AdminCommand.id == cmd.id).first()
            if fresh is not None and fresh.status == "executing":
                fresh.status = "failed"  # type: ignore[assignment]
                db.commit()
            raise
        except Exception as e:
            db.rollback()
            fresh = db.query(AdminCommand).filter(AdminCommand.id == cmd.id).first()
            if fresh is not None and fresh.status == "executing":
                fresh.status = "failed"  # type: ignore[assignment]
                fresh.result_json = json.dumps({"error": str(e)})  # type: ignore[assignment]
                db.commit()
    else:
        audit_event(
            db,
            staff_id=staff.id,
            subject_user_id=int((json.loads(cmd.target_json) or {}).get("user_id", 0)) or None,  # type: ignore[arg-type]
            action="admin.command_created",
            resource="command",
            resource_id=str(cmd.id),
            reason=cmd.reason_code,  # type: ignore[arg-type]
            result=cmd.status,  # type: ignore[arg-type]
        )
        db.commit()
    return {"id": cmd.id, "status": cmd.status}


@router.get("/commands/{command_id}")
def get_command(command_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    cmd = db.query(AdminCommand).filter(AdminCommand.id == command_id).first()
    if not cmd:
        raise HTTPException(status_code=404, detail="Command not found")
    if cmd.requester_id != staff.id:
        _need(staff, "commands.read")
    return {"id": cmd.id, "type": cmd.command_type, "status": cmd.status, "result": json.loads(cmd.result_json or "{}")}  # type: ignore[arg-type]


class DecisionIn(BaseModel):
    approve: bool
    reason: str = ""


@router.post("/approvals/{command_id}/decisions")
def decide_command(
    command_id: int, data: DecisionIn, staff_session=Depends(get_staff_session), db: Session = Depends(get_db)
):
    staff, row = staff_session
    _need(staff, "commands.approve")
    if not _step_up_fresh(row):
        raise HTTPException(status_code=428, detail="Step-up authentication required")
    cmd = db.query(AdminCommand).filter(AdminCommand.id == command_id).first()
    if not cmd:
        raise HTTPException(status_code=404, detail="Command not found")
    if cmd.requester_id == staff.id:
        raise HTTPException(status_code=403, detail="Cannot approve own command")
    # Revalidate the requester at decision time: a deactivated/demoted
    # requester cannot obtain execution through a later approval.
    requester = db.query(AdminPrincipal).filter(AdminPrincipal.id == cmd.requester_id).first()
    if (
        not requester
        or not requester.is_active
        or COMMAND_PERMS.get(cmd.command_type) not in principal_perms(requester.roles or "")  # type: ignore[arg-type, call-overload]
    ):
        cmd.status = "rejected"  # type: ignore[assignment]
        cmd.result_json = json.dumps({"error": "Requester no longer authorized"})  # type: ignore[assignment]
        db.commit()
        raise HTTPException(status_code=403, detail="Requester no longer authorized")
    # Approval expires 24h after creation; changing payload/target would
    # change the stored hash, which is revalidated by the claim below.
    created = cmd.created_at
    if created is not None:
        if getattr(created, "tzinfo", None) is None:
            created = created.replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - created).total_seconds() > APPROVAL_TTL_HOURS * 3600:
            cmd.status = "rejected"  # type: ignore[assignment]
            db.commit()
            raise HTTPException(status_code=409, detail="Approval expired; re-preview the command")
    if not data.approve:
        if not _claim_status(db, cmd.id, "pending", "rejected"):  # type: ignore[arg-type]
            raise HTTPException(status_code=409, detail="Command not pending")
        db.add(ApprovalDecision(command_id=cmd.id, approver_id=staff.id, decision="reject", reason=data.reason))
        db.commit()
        return {"id": cmd.id, "status": "rejected"}
    if not _claim_status(db, cmd.id, "pending", "approved"):  # type: ignore[arg-type]
        raise HTTPException(status_code=409, detail="Command not pending (already decided)")
    db.add(ApprovalDecision(command_id=cmd.id, approver_id=staff.id, decision="approve", reason=data.reason))
    db.commit()
    if not _claim_status(db, cmd.id, "approved", "executing"):  # type: ignore[arg-type]
        raise HTTPException(status_code=409, detail="Command already claimed")
    db.refresh(cmd)
    try:
        _run_command_atomically(db, cmd, staff, "admin.command_decided")
        db.commit()
    except HTTPException as e:
        db.rollback()
        fresh = db.query(AdminCommand).filter(AdminCommand.id == cmd.id).first()
        # Stale previews become rejections (explicit re-preview required);
        # other execution failures stay failed. Neither keeps an effect.
        if fresh is not None and fresh.status == "executing":
            if e.status_code == 409:
                fresh.status = "rejected"  # type: ignore[assignment]
                fresh.result_json = json.dumps({"error": e.detail})  # type: ignore[assignment]
            else:
                fresh.status = "failed"  # type: ignore[assignment]
            db.commit()
        raise
    except Exception as e:
        db.rollback()
        fresh = db.query(AdminCommand).filter(AdminCommand.id == cmd.id).first()
        if fresh is not None and fresh.status == "executing":
            fresh.status = "failed"  # type: ignore[assignment]
            fresh.result_json = json.dumps({"error": str(e)})  # type: ignore[assignment]
            db.commit()
    final = db.query(AdminCommand).filter(AdminCommand.id == cmd.id).first()
    return {"id": cmd.id, "status": final.status if final else cmd.status}


@router.get("/users/{user_id}/usage")
def admin_user_usage(user_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    _need(staff, "usage.read")
    entries = db.query(UsageLedgerEntry).filter(UsageLedgerEntry.user_id == user_id).all()
    balance: dict[str, int] = {}
    for e in entries:
        balance[e.meter] = balance.get(e.meter, 0) + (e.delta or 0)  # type: ignore[call-overload, index]
    return {
        "user_id": user_id,
        "balance": balance,
        "entries": [
            {"meter": e.meter, "delta": e.delta, "type": e.entry_type, "reason": e.reason} for e in entries[-50:]
        ],
    }


@router.get("/applications/{app_id}/trace")
def admin_app_trace(app_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    _need(staff, "applications.inspect")
    from ....models.application import ApplicationDocument, ApplicationEvent

    app = db.query(Application).filter(Application.id == app_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    events = (
        db.query(ApplicationEvent)
        .filter(ApplicationEvent.application_id == app_id)
        .order_by(ApplicationEvent.id.asc())
        .all()
    )
    docs = db.query(ApplicationDocument).filter(ApplicationDocument.application_id == app_id).all()
    return {
        "id": app.id,
        "user_id": app.user_id,
        "job_id": app.job_id,
        "status": str(getattr(app.status, "value", app.status)),
        "attempts": [{"from": e.from_status, "to": e.to_status, "trigger": e.trigger} for e in events],
        "documents": [{"type": d.doc_type, "path": d.file_path, "quality": d.quality_score} for d in docs],
        "verification": "unverified — reconcile receipts before retry",
    }


class PauseIn(BaseModel):
    scope: str
    paused: bool = True
    reason: str = ""


@router.post("/platform/pauses")
def set_platform_pause(data: PauseIn, staff_session=Depends(get_staff_session), db: Session = Depends(get_db)):
    from ....admin.pauses import SUPPORTED_SCOPES, set_pause_db

    staff, row = staff_session
    _need(staff, "platform.emergency_stop")
    if not _step_up_fresh(row):
        raise HTTPException(status_code=428, detail="Step-up authentication required")
    if data.scope not in SUPPORTED_SCOPES:
        raise HTTPException(status_code=422, detail=f"Unknown pause scope. Supported: {sorted(SUPPORTED_SCOPES)}")
    set_pause_db(db, data.scope, data.paused, data.reason, actor=f"staff:{staff.id}")
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.pause",
        resource="platform-pause",
        resource_id=data.scope,
        reason=data.reason,
        result="paused" if data.paused else "resumed",
    )
    db.commit()
    return {"scope": data.scope, "paused": data.paused}


@router.get("/platform/pauses")
def list_platform_pauses(staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import PauseState

    rows = db.query(PauseState).all()
    return {"pauses": {r.scope: {"paused": bool(r.paused), "reason": r.reason} for r in rows}}


class ExportIn(BaseModel):
    report: str = "users"
    format: str = "csv"


REPORT_LIMIT = 10000


def _build_report_content(db: Session, report: str, fmt: str) -> tuple[str, int, bool]:
    """Generate bounded report content shared by ad-hoc exports and schedules.

    Returns (content, row_count, truncated). CSV uses the csv module with
    normalize-before-formula defense; JSON preserves native types with named
    columns. `truncated` is True when the REPORT_LIMIT cap cut rows off.
    """
    from ....exports.safety import csv_text, json_rows

    if report not in ("users", "usage", "audit"):
        raise HTTPException(status_code=422, detail="Unknown report")
    if fmt not in ("csv", "json"):
        raise HTTPException(status_code=422, detail="Unknown format")
    rows: list[list] = []
    truncated = False
    if report == "users":
        users_chunk = db.query(User).order_by(User.id.asc()).limit(REPORT_LIMIT + 1).all()
        for u in users_chunk[:REPORT_LIMIT]:
            rows.append([u.id, u.username, mask_email(str(u.email or "")), bool(u.is_active)])
        header = ["id", "username", "email_masked", "is_active"]
        truncated = len(users_chunk) > REPORT_LIMIT
    elif report == "usage":
        usage_chunk = db.query(UsageLedgerEntry).order_by(UsageLedgerEntry.id.desc()).limit(REPORT_LIMIT + 1).all()
        for e in usage_chunk[:REPORT_LIMIT]:
            rows.append([e.id, e.user_id, e.meter, e.delta, e.entry_type])
        header = ["id", "user_id", "meter", "delta", "type"]
        truncated = len(usage_chunk) > REPORT_LIMIT
    else:
        audit_chunk = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(REPORT_LIMIT + 1).all()
        for a in audit_chunk[:REPORT_LIMIT]:
            rows.append([a.id, a.user_id, a.action])
        header = ["id", "user_id", "action"]
        truncated = len(audit_chunk) > REPORT_LIMIT
    if fmt == "json":
        return json_rows(header, rows), len(rows), truncated
    return csv_text(header, rows), len(rows), truncated


@router.post("/exports", status_code=202)
def create_export(data: ExportIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    import hashlib as _hl
    from datetime import timedelta

    from ....models.admin_cases import ExportJob

    _need(staff, "exports.aggregate")
    content, count, truncated = _build_report_content(db, data.report, data.format)
    job = ExportJob(
        report=data.report,
        format=data.format,
        status="completed_truncated" if truncated else "completed",
        row_count=count,
        checksum=_hl.sha256(content.encode()).hexdigest(),
        content=content,
        requester_id=staff.id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.export_created",
        resource="export",
        resource_id=str(job.id),
        reason=data.report,
        result=f"rows={job.row_count}",
    )
    db.commit()
    return {
        "id": job.id,
        "status": job.status,
        "row_count": job.row_count,
        "checksum": job.checksum,
        "truncated": truncated,
    }


@router.get("/exports/{job_id}")
def export_status(job_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import ExportJob

    _need(staff, "exports.aggregate")
    job = db.query(ExportJob).filter(ExportJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Export not found")
    return {"id": job.id, "status": job.status, "row_count": job.row_count, "checksum": job.checksum}


@router.get("/exports/{job_id}/download")
def export_download(job_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import ExportJob

    _need(staff, "exports.aggregate")
    job = db.query(ExportJob).filter(ExportJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Export not found")
    exp = job.expires_at
    if exp is not None:
        if getattr(exp, "tzinfo", None) is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < datetime.now(timezone.utc):
            raise HTTPException(status_code=410, detail="Export expired")
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.export_download",
        resource="export",
        resource_id=str(job.id),
        result="ok",
    )
    db.commit()
    return {"report": job.report, "format": job.format, "content": job.content, "checksum": job.checksum}


class CaseIn(BaseModel):
    user_id: int
    category: str = "general"
    severity: str = "normal"
    summary: str = ""


@router.post("/cases", status_code=201)
def create_case(data: CaseIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import SupportCase

    _need(staff, "users.read_basic")
    case = SupportCase(
        user_id=data.user_id, category=data.category, severity=data.severity, summary=data.summary, assignee_id=staff.id
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=data.user_id,
        action="admin.case_created",
        resource="case",
        resource_id=str(case.id),
        reason=data.category,
        result=case.status,  # type: ignore[arg-type]
    )
    db.commit()
    return {"id": case.id, "status": case.status}


@router.get("/cases")
def list_cases(status: str | None = None, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import SupportCase

    _need(staff, "users.read_basic")
    q = db.query(SupportCase).order_by(SupportCase.id.desc())
    if status:
        q = q.filter(SupportCase.status == status)
    q = q.limit(100)
    return {"items": [{"id": c.id, "user_id": c.user_id, "category": c.category, "status": c.status} for c in q.all()]}


class CaseEventIn(BaseModel):
    kind: str = "note"
    body: str = ""


@router.post("/cases/{case_id}/events", status_code=201)
def add_case_event(case_id: int, data: CaseEventIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import CaseEvent, SupportCase

    _need(staff, "users.read_basic")
    case = db.query(SupportCase).filter(SupportCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    ev = CaseEvent(
        case_id=case.id,
        actor_id=staff.id,
        kind=data.kind if data.kind in ("note", "customer-visible", "action") else "note",
        body=data.body,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=case.user_id,  # type: ignore[arg-type]
        action="admin.case_event",
        resource="case",
        resource_id=str(case.id),
        reason=data.kind,
        result=f"event={ev.id}",
    )
    db.commit()
    return {"id": ev.id}


class CaseCompensate(BaseModel):
    meter: str = "resume.generated"
    units: int = 1
    operation_key: str = ""


@router.post("/cases/{case_id}/compensate", status_code=202)
def compensate_from_case(case_id: int, data: CaseCompensate, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from sqlalchemy.exc import IntegrityError

    from ....models.admin_cases import SupportCase

    _need(staff, "usage.compensate")
    case = db.query(SupportCase).filter(SupportCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    target = {"user_id": case.user_id}
    payload = {"meter": data.meter, "units": data.units}
    units = _validate_compensate(db, target, payload, 0)
    key = data.operation_key or f"case:{case_id}:compensate:{data.meter}"
    phash = _payload_hash(target, payload)
    cmd = AdminCommand(
        command_type="usage.compensate",
        target_json=json.dumps(target),
        payload_json=json.dumps(payload),
        payload_hash=phash,
        reason_code="CASE_COMPENSATION",
        case_id=str(case_id),
        idempotency_key=key,
        requester_id=staff.id,
        status="pending" if units > AUTO_APPROVE_CAP["usage.compensate"] else "approved",
    )
    db.add(cmd)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = (
            db.query(AdminCommand)
            .filter(AdminCommand.idempotency_key == key, AdminCommand.requester_id == staff.id)
            .first()
        )
        if existing and existing.payload_hash != phash:
            raise HTTPException(status_code=409, detail="Idempotency conflict")
        if existing:
            return {"id": existing.id, "status": existing.status}
        raise HTTPException(status_code=409, detail="Duplicate command")
    db.refresh(cmd)
    if cmd.status == "approved":
        if not _claim_status(db, cmd.id, "approved", "executing"):  # type: ignore[arg-type]
            raise HTTPException(status_code=409, detail="Command already claimed")
        try:
            result = _execute_command(db, cmd, staff)
        except HTTPException:
            cmd.status = "failed"  # type: ignore[assignment]
            db.commit()
            raise
        cmd.status = "executed"  # type: ignore[assignment]
        cmd.result_json = json.dumps(result)  # type: ignore[assignment]
        audit_event(
            db,
            staff_id=staff.id,
            subject_user_id=case.user_id,  # type: ignore[arg-type]
            action="admin.command_created",
            resource="command",
            resource_id=str(cmd.id),
            reason="CASE_COMPENSATION",
            result=cmd.status,  # type: ignore[arg-type]
        )
        db.commit()
    else:
        audit_event(
            db,
            staff_id=staff.id,
            subject_user_id=case.user_id,  # type: ignore[arg-type]
            action="admin.command_created",
            resource="command",
            resource_id=str(cmd.id),
            reason="CASE_COMPENSATION",
            result=cmd.status,  # type: ignore[arg-type]
        )
        db.commit()
    return {"id": cmd.id, "status": cmd.status}


class DataRequestIn(BaseModel):
    user_id: int
    type: str = "deletion"


@router.post("/data-requests", status_code=202)
def create_data_request(data: DataRequestIn, staff_session=Depends(get_staff_session), db: Session = Depends(get_db)):
    from ....models.admin_cases import DataRequest
    from ....privacy.deletion import execute_deletion

    staff, row = staff_session
    _need(staff, "privacy.fulfill")
    if not _step_up_fresh(row):
        raise HTTPException(status_code=428, detail="Step-up authentication required")
    if data.type != "deletion":
        raise HTTPException(status_code=422, detail="Only deletion supported in sprint")
    req = DataRequest(user_id=data.user_id, type=data.type, status="executing")
    db.add(req)
    db.commit()
    try:
        result = execute_deletion(db, data.user_id)
        req.status = result.get("status", "failed")
        audit_event(
            db,
            staff_id=staff.id,
            subject_user_id=data.user_id,
            action="admin.data_request",
            resource="data-request",
            resource_id=str(req.id),
            reason=data.type,
            result=req.status,  # type: ignore[arg-type]
        )
        db.commit()
    except Exception as e:
        req.status = "failed"  # type: ignore[assignment]
        db.commit()
        raise HTTPException(status_code=500, detail=f"Deletion failed: {e}")
    if req.status != "completed":
        raise HTTPException(status_code=500, detail=f"Deletion incomplete: {result.get('failed')}")
    return {"id": req.id, "status": req.status, "result": result}


class IncidentIn(BaseModel):
    title: str
    severity: str = "normal"


@router.post("/incidents", status_code=201)
def create_incident(data: IncidentIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import Incident

    _need(staff, "platform.emergency_stop")
    inc = Incident(title=data.title, severity=data.severity, status="open")
    db.add(inc)
    db.commit()
    db.refresh(inc)
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.incident_created",
        resource="incident",
        resource_id=str(inc.id),
        reason=data.severity,
        result=inc.status,  # type: ignore[arg-type]
    )
    db.commit()
    return {"id": inc.id, "status": inc.status}


@router.get("/incidents")
def list_incidents(staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import Incident

    _need(staff, "platform.emergency_stop")
    return {
        "items": [
            {"id": i.id, "title": i.title, "status": i.status}
            for i in db.query(Incident).order_by(Incident.id.desc()).limit(100).all()
        ]
    }


@router.get("/metrics")
def list_metrics(staff=Depends(get_staff)):
    from ....admin.metrics import REGISTRY

    _need(staff, "analytics.read")
    return {"metrics": REGISTRY}


@router.get("/metrics/{metric_id}")
def get_metric(metric_id: str, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....admin.metrics import REGISTRY, compute

    _need(staff, "analytics.read")
    meta = next((m for m in REGISTRY if m["id"] == metric_id), None)
    if not meta:
        raise HTTPException(status_code=404, detail="Unknown metric")
    try:
        result = compute(db, metric_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Compute failed: {e}")
    return {**meta, **result, "freshness": datetime.now(timezone.utc).isoformat()}


@router.get("/dashboards/founder")
def founder_dashboard(staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....admin.metrics import compute

    _need(staff, "analytics.read")
    out = {}
    for mid in ("north_star", "activation", "wau", "interview_conversion_30d", "empty_search_rate"):
        try:
            out[mid] = compute(db, mid)
        except Exception as e:
            out[mid] = {"error": str(e)}
    return {"cards": out, "freshness": datetime.now(timezone.utc).isoformat(), "billing": "readiness-only"}


@router.get("/dashboards/operations")
def operations_dashboard(staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.search_run import SearchRun

    _need(staff, "search_runs.inspect")
    runs = db.query(SearchRun).order_by(SearchRun.id.desc()).limit(50).all()
    failed = sum(1 for r in runs if str(getattr(r, "status", "")) == "failed")
    return {"recent": len(runs), "failed": failed, "freshness": datetime.now(timezone.utc).isoformat()}


class ScheduleIn(BaseModel):
    report: str = "users"
    cadence: str = "weekly"


REPORT_KINDS = ("users", "usage", "audit")
REPORT_CADENCES = ("once", "daily", "weekly", "monthly")


@router.post("/report-schedules", status_code=201)
def create_schedule(data: ScheduleIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_analytics import ReportSchedule

    _need(staff, "reports.schedule")
    if data.report not in REPORT_KINDS:
        raise HTTPException(status_code=422, detail="Unknown report")
    if data.cadence not in REPORT_CADENCES:
        raise HTTPException(status_code=422, detail="Unknown cadence")
    dup = (
        db.query(ReportSchedule)
        .filter(
            ReportSchedule.report == data.report,
            ReportSchedule.cadence == data.cadence,
            ReportSchedule.owner_id == staff.id,
            ReportSchedule.status == "active",
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="Active schedule already exists for this report/cadence")
    sched = ReportSchedule(report=data.report, cadence=data.cadence, owner_id=staff.id, status="active")
    db.add(sched)
    db.commit()
    db.refresh(sched)
    return {"id": sched.id, "status": sched.status}


class RecipientIn(BaseModel):
    email: str


@router.post("/report-schedules/{schedule_id}/recipients", status_code=201)
def add_recipient(schedule_id: int, data: RecipientIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_analytics import ReportSchedule
    from ....models.admin_delivery import ScheduleRecipient

    _need(staff, "reports.schedule")
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found")
    email = data.email.strip().lower()
    # Allowlist: only enrolled staff identities — never arbitrary addresses.
    owner = db.query(AdminPrincipal).filter(AdminPrincipal.email == email, AdminPrincipal.is_active == True).first()  # noqa: E712
    if not owner:
        raise HTTPException(status_code=422, detail="Recipient must be an enrolled staff identity")
    row = ScheduleRecipient(schedule_id=sched.id, email=email)
    db.add(row)
    db.commit()
    return {"schedule_id": sched.id, "email": email}


@router.post("/report-schedules/{schedule_id}/run", status_code=202)
def run_schedule(schedule_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    import hashlib as _hl
    from datetime import timedelta

    from ....models.admin_analytics import ReportSchedule
    from ....models.admin_cases import ExportJob
    from ....models.admin_delivery import ScheduleDelivery, ScheduleRecipient

    _need(staff, "reports.schedule")
    sched = db.query(ReportSchedule).filter(ReportSchedule.id == schedule_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found")
    # Re-authorize every run: owner must still be active staff.
    owner = db.query(AdminPrincipal).filter(AdminPrincipal.id == sched.owner_id).first()
    if not owner or not owner.is_active:
        sched.status = "paused"  # type: ignore[assignment]
        db.commit()
        raise HTTPException(status_code=403, detail="Schedule owner deprovisioned; paused")
    if sched.owner_id != staff.id:
        _need(staff, "commands.approve")
    recipients = db.query(ScheduleRecipient).filter(ScheduleRecipient.schedule_id == sched.id).all()
    if not recipients:
        raise HTTPException(status_code=422, detail="Add an allowlisted recipient first")
    # Revalidate recipients at run time (revoked staff lose delivery).
    live = [
        r
        for r in recipients
        if db.query(AdminPrincipal).filter(AdminPrincipal.email == r.email, AdminPrincipal.is_active == True).first()  # noqa: E712
    ]
    if not live:
        raise HTTPException(status_code=422, detail="No eligible recipients remain")
    content, count, _truncated = _build_report_content(db, str(sched.report), "csv")
    job = ExportJob(
        report=sched.report,
        format="csv",
        status="completed",
        row_count=count,
        checksum=_hl.sha256(content.encode()).hexdigest(),
        content=content,
        requester_id=staff.id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db.add(job)
    db.flush()
    # Honest manual-download semantics: no scheduler or recipient transport
    # exists, so the run produces an artifact for authenticated download. It
    # is NEVER labeled sent/delivered/queued — only ready_for_download.
    delivery = ScheduleDelivery(schedule_id=sched.id, export_job_id=job.id, status="ready_for_download")
    db.add(delivery)
    sched.last_run_at = datetime.now(timezone.utc)  # type: ignore[assignment]
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.schedule_run",
        resource="report-schedule",
        resource_id=str(sched.id),
        result=f"delivery={delivery.id if hasattr(delivery, 'id') else '?'}",
    )
    db.commit()
    db.refresh(delivery)
    db.refresh(job)
    return {
        "id": sched.id,
        "status": "ready_for_download",
        "delivery_id": delivery.id,
        "export_job_id": job.id,
    }


@router.get("/deliveries/{delivery_id}")
def get_delivery(delivery_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import ExportJob
    from ....models.admin_delivery import ScheduleDelivery

    _need(staff, "reports.schedule")
    delivery = db.query(ScheduleDelivery).filter(ScheduleDelivery.id == delivery_id).first()
    if not delivery:
        raise HTTPException(status_code=404, detail="Delivery not found")
    # Re-authorize the read: schedule owner, an explicit recipient, or an
    # approver — never any holder of the generic schedule permission.
    from ....models.admin_analytics import ReportSchedule
    from ....models.admin_delivery import ScheduleRecipient as _Recipient

    sched = db.query(ReportSchedule).filter(ReportSchedule.id == delivery.schedule_id).first()
    if sched is not None:
        is_owner = sched.owner_id == staff.id
        is_recipient = (
            db.query(_Recipient)
            .filter(_Recipient.schedule_id == sched.id, _Recipient.email == (staff.email or "").lower())
            .first()
            is not None
        )
        if not (is_owner or is_recipient) and not can(staff, "commands.approve"):
            raise HTTPException(status_code=403, detail="Not a recipient of this delivery")
    job = db.query(ExportJob).filter(ExportJob.id == delivery.export_job_id).first()
    preview = (job.content or "").splitlines()[:3] if job else []
    return {
        "id": delivery.id,
        "status": delivery.status,
        "row_count": job.row_count if job else 0,
        "preview": "\n".join(str(line) for line in preview),
        "transport": "none-manual-download",
        "retrieval": "authenticated-download",
        "export_job_id": delivery.export_job_id,
        "download": f"/api/admin/v1/exports/{delivery.export_job_id}/download" if delivery.export_job_id else None,
    }


class ViewIn(BaseModel):
    scope: str
    name: str
    filters: dict = {}


@router.post("/views", status_code=201)
def create_view(data: ViewIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_delivery import SavedView

    if data.scope not in ("users", "runs", "audit"):
        raise HTTPException(status_code=422, detail="Unknown scope")
    row = SavedView(owner_id=staff.id, scope=data.scope, name=data.name, filters_json=json.dumps(data.filters))
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name}


@router.get("/views")
def list_views(scope: str | None = None, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_delivery import SavedView

    q = db.query(SavedView).order_by(SavedView.id.desc())
    if scope:
        q = q.filter(SavedView.scope == scope)
    q = q.limit(100)
    return {"items": [{"id": v.id, "name": v.name, "scope": v.scope} for v in q.all()]}


class ExperimentIn(BaseModel):
    name: str
    primary_metric: str = "activation"
    variants: list[str] = ["a", "b"]


@router.post("/experiments", status_code=201)
def create_experiment(data: ExperimentIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    import hashlib as _hl

    from ....models.admin_experiments import Experiment

    _need(staff, "analytics.read")
    if "submit" in data.name.lower() or "autonomous" in data.name.lower():
        raise HTTPException(status_code=422, detail="No unreviewed autonomous-submission experiments")
    row = Experiment(
        name=data.name,
        primary_metric=data.primary_metric,
        variants_json=json.dumps(data.variants[:4] or ["a", "b"]),
        status="running",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, "fingerprint": _hl.sha256(data.name.encode()).hexdigest()[:8]}


class ExposeIn(BaseModel):
    unit: str


@router.post("/experiments/{experiment_id}/expose")
def expose_experiment(experiment_id: int, data: ExposeIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    import hashlib as _hl

    from ....models.admin_experiments import Experiment, ExperimentExposure

    _need(staff, "analytics.read")
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")
    existing = (
        db.query(ExperimentExposure)
        .filter(ExperimentExposure.experiment_id == exp.id, ExperimentExposure.unit == data.unit)
        .first()
    )
    if existing:
        return {"variant": existing.variant, "deduplicated": True}
    variants = json.loads(exp.variants_json or '["a", "b"]')  # type: ignore[arg-type]
    digest = int(_hl.sha256(f"{exp.id}:{data.unit}".encode()).hexdigest(), 16)
    variant = variants[digest % len(variants)]
    db.add(ExperimentExposure(experiment_id=exp.id, unit=data.unit, variant=variant))
    db.commit()
    return {"variant": variant, "deduplicated": False}


@router.get("/experiments/{experiment_id}/results")
def experiment_results(experiment_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_experiments import Experiment, ExperimentExposure

    _need(staff, "analytics.read")
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")
    rows = db.query(ExperimentExposure).filter(ExperimentExposure.experiment_id == exp.id).all()
    by_variant: dict[str, int] = {}
    for r in rows:
        by_variant[r.variant] = by_variant.get(r.variant, 0) + 1  # type: ignore[call-overload, index]
    return {"id": exp.id, "exposures": len(rows), "by_variant": by_variant, "primary_metric": exp.primary_metric}


@router.post("/privacy/retention/run")
def run_retention(staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_cases import ExportJob

    _need(staff, "privacy.fulfill")
    now = datetime.now(timezone.utc)
    purged = 0
    for job in db.query(ExportJob).all():
        exp = job.expires_at
        if exp is not None:
            if getattr(exp, "tzinfo", None) is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp < now and job.content:
                job.content = ""  # type: ignore[assignment]
                purged += 1
    db.commit()
    return {"purged_exports": purged}


@router.post("/privacy/replay")
def replay_tombstones(staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....privacy.deletion import replay_tombstones as run_replay

    _need(staff, "privacy.fulfill")
    result = run_replay(db)
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.restore_replay",
        resource="privacy",
        result=f"removed={result['removed']}",
    )
    db.commit()
    return result


class FlagIn(BaseModel):
    flag: str
    value: dict = {}
    owner: str = ""


@router.post("/flags", status_code=201)
def publish_flag(data: FlagIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_analytics import FlagVersion

    _need(staff, "config.release")
    latest = db.query(FlagVersion).filter(FlagVersion.flag == data.flag).order_by(FlagVersion.version.desc()).first()
    v = (latest.version + 1) if latest else 1
    row = FlagVersion(
        flag=data.flag, version=v, value_json=json.dumps(data.value), owner=data.owner or f"staff:{staff.id}"
    )
    db.add(row)
    db.commit()
    audit_event(
        db,
        staff_id=staff.id,
        subject_user_id=None,
        action="admin.flag_published",
        resource="flag",
        resource_id=f"{data.flag}:v{v}",
        result="ok",
    )
    db.commit()
    return {"flag": data.flag, "version": v}


class OutboxIn(BaseModel):
    event_id: str
    event_name: str
    payload: dict = {}
    schema_version: int = 1


@router.post("/outbox/publish", status_code=201)
def outbox_publish(data: OutboxIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_tail import OutboxEvent

    _need(staff, "analytics.read")
    existing = db.query(OutboxEvent).filter(OutboxEvent.event_id == data.event_id).first()
    if existing:
        return {"event_id": existing.event_id, "deduplicated": True}
    row = OutboxEvent(
        event_id=data.event_id,
        event_name=data.event_name,
        schema_version=data.schema_version,
        payload_json=json.dumps(data.payload),
        status="pending",
    )
    db.add(row)
    db.commit()
    return {"event_id": row.event_id, "deduplicated": False}


class FindingIn(BaseModel):
    dimension: str = ""
    severity: str = "normal"
    detail: str = ""
    application_id: int | None = None
    doc_type: str | None = None
    file_path: str | None = None


def _finding_targets(row) -> dict:
    return {
        "application_id": getattr(row, "application_id", None),
        "doc_type": getattr(row, "doc_type", None),
        "file_path": getattr(row, "file_path", None),
    }


@router.post("/quality/findings", status_code=201)
def create_finding(data: FindingIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_tail import QualityFinding

    _need(staff, "quality.review")
    if data.doc_type is not None and data.doc_type not in ("resume", "cover_letter"):
        raise HTTPException(status_code=422, detail="doc_type must be resume or cover_letter")
    row = QualityFinding(
        dimension=data.dimension,
        severity=data.severity,
        detail=data.detail,
        status="open",
        application_id=data.application_id,
        doc_type=data.doc_type,
        file_path=data.file_path,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, **_finding_targets(row)}


@router.post("/quality/findings/{finding_id}/quarantine")
def quarantine_finding(finding_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_tail import QualityFinding

    _need(staff, "quality.review")
    row = db.query(QualityFinding).filter(QualityFinding.id == finding_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Finding not found")
    if getattr(row, "application_id", None) is None:
        raise HTTPException(status_code=422, detail="Quarantine requires a linked application_id")
    row.status = "quarantined"  # type: ignore[assignment]
    db.commit()
    return {"id": row.id, "status": row.status, **_finding_targets(row)}


def assert_not_quarantined(db: Session, application_id: int, doc_type: str | None = None) -> None:
    """Admin-package re-export of the shared quarantine guard."""
    from ....admin.quarantine import assert_not_quarantined as _guard

    _guard(db, application_id, doc_type)


class ReleaseIn(BaseModel):
    route: str
    version: str
    evaluation: dict = {}


@router.post("/quality/releases", status_code=201)
def create_release(data: ReleaseIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_tail import ModelRelease

    _need(staff, "quality.review")
    row = ModelRelease(route=data.route, version=data.version, status="draft", evaluation=json.dumps(data.evaluation))
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status}


class CohortIn(BaseModel):
    name: str
    rule: dict = {}


@router.post("/cohorts", status_code=201)
def create_cohort(data: CohortIn, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_tail import CohortSegment

    _need(staff, "cohorts.read")
    row = CohortSegment(name=data.name, rule_json=json.dumps(data.rule), created_by=staff.id)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id}


@router.get("/cohorts/{cohort_id}/evaluate")
def evaluate_cohort(cohort_id: int, staff=Depends(get_staff), db: Session = Depends(get_db)):
    from ....models.admin_tail import CohortSegment

    _need(staff, "cohorts.read")
    row = db.query(CohortSegment).filter(CohortSegment.id == cohort_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Cohort not found")
    rule = json.loads(row.rule_json or "{}")  # type: ignore[arg-type]
    # Sprint evaluator: zero-match streak rule over recent search runs.
    from ....models.search_run import SearchRun

    runs = db.query(SearchRun).order_by(SearchRun.id.desc()).limit(500).all()
    streak = int(rule.get("min_zero_match_streak", 3))
    by_user: dict = {}
    for r in runs:
        uid = getattr(r, "user_id", None)
        by_user.setdefault(uid, []).append(int(getattr(r, "jobs_matched", 0) or 0))
    count = sum(1 for seq in by_user.values() if len(seq) >= streak and all(v == 0 for v in seq[:streak]))
    return {"id": row.id, "count": count, "rule_version": "v1"}
