"""P2: the single-user CV generator is off by default."""

from datetime import datetime, timezone
from unittest.mock import patch

from src.db import create_session
from src.models.application import Application, ApplicationStatus
from src.models.job import Job
from tests.conftest import auth_header


def _make_application(client) -> int:
    db = create_session()
    job = Job(title="Dev", company_name="Co", source="t", url="https://example.com/p2", description="python")
    db.add(job)
    db.flush()
    row = Application(
        job_id=job.id,
        user_id=client.user_id,
        status=ApplicationStatus.DISCOVERED,
        created_at=datetime.now(timezone.utc),
    )
    db.add(row)
    db.commit()
    app_id = row.id
    db.close()
    return app_id


def _generate(client, app_id):
    return client.post(f"/applications/{app_id}/generate-resume", headers=auth_header(client.user_token))


def test_generate_resume_returns_503_by_default(client):
    app_id = _make_application(client)
    with patch("src.apply.resume_generator.ResumeGenerator") as generator:
        r = _generate(client, app_id)
    assert r.status_code == 503
    assert r.json()["detail"] == "CV builder is being rebuilt"
    generator.assert_not_called()


def test_no_quota_consumed_when_disabled(client):
    app_id = _make_application(client)
    with patch("src.entitlements.guard") as guard, patch("src.apply.resume_generator.ResumeGenerator"):
        _generate(client, app_id)
    guard.assert_not_called()
