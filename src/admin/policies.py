"""Admin policy engine — role/resource/field checks outside the UI."""

from __future__ import annotations

ROLE_PERMS: dict[str, set[str]] = {
    "owner": {
        "users.read_basic",
        "users.read_contact",
        "search_runs.inspect",
        "audit.read",
        "staff.revoke",
        "usage.compensate",
        "usage.read",
        "commands.approve",
        "commands.read",
        "applications.inspect",
        "exports.aggregate",
        "platform.emergency_stop",
        "privacy.fulfill",
        "analytics.read",
        "reports.schedule",
        "config.release",
        "quality.review",
        "cohorts.read",
    },
    "support": {"users.read_basic", "search_runs.inspect", "usage.read"},
    "support_lead": {"users.read_basic", "search_runs.inspect", "usage.read", "usage.compensate", "commands.read"},
    "auditor": {"audit.read"},
}

SUPPORT_ROLES = {"owner", "support"}


def principal_perms(roles_csv: str) -> set[str]:
    perms: set[str] = set()
    for r in (roles_csv or "").split(","):
        r = r.strip()
        if r in ROLE_PERMS:
            perms |= ROLE_PERMS[r]
    return perms


def can(principal, perm: str) -> bool:
    if principal is None or not getattr(principal, "is_active", False):
        return False
    return perm in principal_perms(getattr(principal, "roles", "") or "")


def mask_email(email: str) -> str:
    try:
        local, domain = email.split("@", 1)
        if len(local) <= 1:
            return f"*@{domain}"
        return f"{local[0]}***@{domain}"
    except Exception:
        return "***"
