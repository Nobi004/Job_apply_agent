"""Explicit synthetic staff fixtures (no production bootstrap loophole)."""
from src.auth import hash_password
from src.db import create_session
from src.models.admin import AdminPrincipal

OWNER_EMAIL = "owner@example.com"
OWNER_PASSWORD = "OwnerPass1234!x"


def provision_owner(email: str = OWNER_EMAIL, password: str = OWNER_PASSWORD, roles: str = "owner") -> int:
    db = create_session()
    try:
        existing = db.query(AdminPrincipal).filter(AdminPrincipal.email == email).first()
        if existing:
            return existing.id
        principal = AdminPrincipal(email=email, hashed_password=hash_password(password), roles=roles)
        db.add(principal)
        db.commit()
        db.refresh(principal)
        return principal.id
    finally:
        db.close()


def staff_token(client, email: str = OWNER_EMAIL, password: str = OWNER_PASSWORD) -> str:
    provision_owner(email, password)
    r = client.post("/api/admin/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]
