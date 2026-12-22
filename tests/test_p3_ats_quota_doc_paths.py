"""P3: ATS routes are metered; documents stay inside the user's own folder."""

from src.db import create_session
from src.models.admin_ops import UsageOperation
from src.models.application import Application, ApplicationStatus
from src.models.job import Job
from tests.conftest import auth_header


def _make_application(client) -> int:
    db = create_session()
    job = Job(title="Dev", company_name="Co", source="t", url="https://example.com/p3", description="python")
    db.add(job)
    db.flush()
    row = Application(job_id=job.id, user_id=client.user_id, status=ApplicationStatus.DISCOVERED)
    db.add(row)
    db.commit()
    app_id = row.id
    db.close()
    return app_id


def _add_document(client, app_id, file_path):
    return client.post(
        f"/applications/{app_id}/documents",
        params={"doc_type": "resume", "file_path": file_path},
        headers=auth_header(client.user_token),
    )


def test_ats_scan_counts_meter(client):
    r = client.post("/ats/scan", json={"resume_text": "Skills: Python"}, headers=auth_header(client.user_token))
    assert r.status_code == 200, r.text
    db = create_session()
    ops = db.query(UsageOperation).filter_by(user_id=client.user_id, meter="ats.scan_completed").all()
    statuses = [op.status for op in ops]
    db.close()
    assert statuses == ["consumed"]


def test_document_path_outside_user_dir_rejected(client):
    app_id = _make_application(client)
    other = client.user_id + 1
    for path in ("/etc/hosts", f"data/cover_letters/{other}/1.txt", f"users/{other}/resumes/abc"):
        assert _add_document(client, app_id, path).status_code == 400, path
    for path in (f"data/cover_letters/{client.user_id}/1.txt", f"users/{client.user_id}/resumes/abc"):
        assert _add_document(client, app_id, path).status_code == 201, path


def test_document_path_traversal_rejected(client):
    app_id = _make_application(client)
    uid = client.user_id
    for path in (
        "../../etc/passwd",
        f"users/{uid}/../../etc/passwd",
        f"data/cover_letters/{uid}/../{uid + 1}/1.txt",
    ):
        assert _add_document(client, app_id, path).status_code == 400, path
