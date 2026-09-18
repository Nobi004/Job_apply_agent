"""Provision staff owners via server access (audited, fail-closed).

Usage:
    python scripts/provision_staff.py --email owner@example.com [--role owner]

Prompts for a password (min 12 chars). Fails closed unless an explicit
email is provided; there are no default credentials anywhere in this flow.
"""

from __future__ import annotations

import argparse
import getpass
import logging
import sys

sys.path.insert(0, ".")

from src.auth import hash_password  # noqa: E402
from src.db import create_session  # noqa: E402
from src.models.admin import AdminPrincipal  # noqa: E402

logger = logging.getLogger("careeros.provision")


def provision(email: str, password: str, role: str = "owner") -> AdminPrincipal:
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters")
    db = create_session()
    try:
        existing = db.query(AdminPrincipal).filter(AdminPrincipal.email == email.strip().lower()).first()
        if existing:
            if not existing.is_active:
                existing.is_active = True
                db.commit()
            logger.info("Staff already enrolled: %s", email)
            return existing
        principal = AdminPrincipal(
            email=email.strip().lower(),
            hashed_password=hash_password(password),
            roles=role,
        )
        db.add(principal)
        db.commit()
        db.refresh(principal)
        logger.info("Staff provisioned: %s role=%s id=%s", email, role, principal.id)
        return principal
    finally:
        db.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Provision a staff principal (audited, fail-closed).")
    parser.add_argument("--email", required=True, help="Staff email (explicit; no defaults)")
    parser.add_argument("--role", default="owner", help="Comma-separated roles")
    args = parser.parse_args()
    password = getpass.getpass("Staff password (min 12 chars): ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match")
    provision(args.email, password, args.role)
    print(f"Provisioned {args.email}")


if __name__ == "__main__":
    main()
