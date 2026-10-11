"""Authenticated free workflows persist data without invoking paid providers."""

import hashlib
import io
from datetime import datetime, timezone

import pytest

from tests.test_free_demo import client
from src.api import free_demo, free_features
from src.auth import create_access_token
from src.models.candidate import CandidateProfile
from src.models.user import User


@pytest.fixture
def personal(client):
    with free_demo.create_session() as db:
        users = []
        for index in range(2):
            user = User(email=f'free-test-{index}@example.com', username=f'free-test-{index}',
                        hashed_password='unused-test-hash', email_verified_at=datetime.now(timezone.utc))
            db.add(user)
            db.flush()
            db.add(CandidateProfile(user_id=user.id, name='Test Candidate', email=user.email))
            users.append(user.id)
        db.commit()
    headers = [{'Authorization': 'Bearer ' + create_access_token({'sub': str(uid)})} for uid in users]
    return client, headers, users


def test_profile_persistence_and_account_isolation(personal):
    api, headers, _ = personal
    assert api.put('/profile', headers=headers[0], json={'title': 'Python Developer', 'summary': 'Test profile'}).status_code == 200
    assert api.get('/profile', headers=headers[0]).json()['title'] == 'Python Developer'
    assert api.get('/profile', headers=headers[1]).json()['title'] is None
    assert api.post('/profile/skills', headers=headers[0], json={'name': 'Python'}).status_code == 201
    assert len(api.get('/profile/skills', headers=headers[0]).json()) == 1
    assert api.get('/profile/skills', headers=headers[1]).json() == []


def test_live_search_save_and_shared_feed_cache(personal, monkeypatch):
    api, headers, _ = personal
    calls = []
    class Feed:
        def raise_for_status(self): pass
        def json(self):
            return {'jobs': [{'title': 'Python Developer', 'company_name': 'Fixture Company',
                              'description': '<p>Python SQL development</p>', 'url': 'https://remotive.com/remote-jobs/software-dev/test-123', 'tags': ['Python']}]}
    def fetch(*args, **kwargs):
        calls.append(args[0])
        return Feed()
    monkeypatch.setattr(free_features.requests, 'get', fetch)
    assert api.post('/profile/skills', headers=headers[0], json={'name': 'Python'}).status_code == 201
    result = api.post('/search/now', headers=headers[0])
    assert result.status_code == 200, result.text
    assert result.json()['jobs_found'] == 1
    rows = api.get('/jobs', headers=headers[0]).json()['items']
    assert len(rows) == 1 and rows[0]['source'] == 'Remotive'
    assert rows[0]['total_score'] == 100
    job_id = rows[0]['id']
    assert api.post(f'/search/jobs/{job_id}/save', headers=headers[0]).status_code == 200
    assert api.get('/search/jobs/saved', headers=headers[0]).json()[0]['id'] == job_id
    assert api.get('/search/jobs/saved', headers=headers[1]).json() == []
    assert api.post(f'/search/jobs/{job_id}/unsave', headers=headers[1]).status_code == 404
    assert api.post(f'/search/jobs/{job_id}/unsave', headers=headers[0]).status_code == 200
    assert api.get('/search/jobs/saved', headers=headers[0]).json() == []
    assert api.get('/jobs', headers=headers[0]).json()['items'][0]['id'] == job_id
    from src.models.user_job_state import UserJobState
    with free_demo.create_session() as db:
        state = db.query(UserJobState).filter_by(user_id=personal[2][0], job_id=job_id).one()
        assert not state.saved and not state.ignored
    assert api.get('/jobs', headers=headers[1]).json()['items'] == []
    assert api.post('/profile/skills', headers=headers[1], json={'name': 'Rust'}).status_code == 201
    assert api.put('/profile/search-settings', headers=headers[1], json={'min_match_score': 0}).status_code == 200
    assert api.post('/search/now', headers=headers[1]).status_code == 200
    assert api.get('/jobs', headers=headers[1]).json()['items'][0]['total_score'] == 0
    assert api.get('/jobs', headers=headers[0]).json()['items'][0]['total_score'] == 100
    assert api.post(f'/search/jobs/{job_id}/ignore', headers=headers[0]).status_code == 200
    assert api.get('/jobs', headers=headers[0]).json()['items'] == []
    assert api.get('/jobs', headers=headers[1]).json()['items'][0]['id'] == job_id
    assert api.post(f'/search/jobs/{job_id}/save', headers=headers[0]).status_code == 200
    assert api.get('/jobs', headers=headers[0]).json()['items'][0]['id'] == job_id
    assert len(calls) == 1
    app = api.post('/applications', headers=headers[0], json={'job_id': job_id}).json()
    aid = app['id']
    summary = api.get('/tracking/lifecycle', headers=headers[0]).json()
    assert summary['total_applications'] == 1 and summary['by_status'] == {'discovered': 1}
    assert summary['response_rate'] == 0
    assert api.get('/tracking/lifecycle', headers=headers[1]).json()['total_applications'] == 0
    assert api.get('/tracking/funnel', headers=headers[0]).json()['discovered'] == 1
    assert api.get(f'/tracking/applications/{aid}/timeline', headers=headers[0]).status_code == 200
    assert api.get(f'/tracking/applications/{aid}/timeline', headers=headers[1]).status_code == 404
    assert api.get('/career/feedback/stats', headers=headers[0]).status_code == 200
    # SQLite returns naive timestamps; analytics must still read applied records.
    for status in ('qualified', 'prepared', 'ready_to_apply', 'applied', 'submitted'):
        response = api.patch(f'/applications/{aid}/status', headers=headers[0], json={'status': status})
        assert response.status_code == 200, response.text
    assert api.get('/tracking/lifecycle', headers=headers[0]).json()['applied'] == 1
    assert api.get('/tracking/funnel', headers=headers[0]).json()['applied'] == 1


def test_offline_analysis_and_real_interview_content(personal, monkeypatch):
    api, headers, _ = personal
    import src.ai.providers
    monkeypatch.setattr(src.ai.providers, 'create_client', lambda *a, **kw: pytest.fail('Paid/LLM client invoked'))
    response = api.post('/ats/scan', headers=headers[0], json={'resume_text': 'Test Candidate\nExperience\nPython SQL developer\nEducation\nSkills\nPython SQL', 'job_description': 'Python developer with SQL'})
    assert response.status_code == 200, response.text
    assert response.json()['source'] == 'fallback'
    assert set(response.json()['matched_keywords']) == {'python', 'developer', 'sql'}
    gap = api.post('/ats/skill-gap', headers=headers[0], json={'candidate_skills': ['Python'], 'job_description': 'Python SQL developer'})
    assert gap.status_code == 200, gap.text
    assert 'r' not in [item['skill'] for item in gap.json()['missing_skills']]
    inline = api.post('/ats/scan', headers=headers[0], json={'resume_text': 'Test Candidate\nSkills: Python, SQL\nExperience\nEngineer 2022-2025'})
    assert 'No skills section detected' not in inline.json()['content_issues']
    from src.resume.parser import _parse_local
    assert 'phone' not in _parse_local('Test Candidate\nEngineer 2022-2025')['contact']
    prep = api.post('/networking/interview-prep', headers=headers[0], json={'company': 'Fixture Co', 'role': 'Software Engineer'})
    assert prep.status_code == 200, prep.text
    assert prep.json()['questions'] and prep.json()['checklist'] and prep.json()['day_of_tips']


def test_upload_parse_primary_confirm_and_ownership(personal, monkeypatch, tmp_path):
    api, headers, _ = personal
    from src.api.routes import resumes
    monkeypatch.setattr(resumes, 'DATA_ROOT', tmp_path)
    monkeypatch.setattr(resumes, '_llm_client', lambda: pytest.fail('LLM parser invoked'))
    text = b'Test Candidate\ntest@example.com\nSkills: Python, SQL\nExperience\nBuilt sample applications.\n'
    response = api.post('/resumes', headers=headers[0], files={'file': ('fixture.txt', text, 'text/plain')}, data={'label': 'Fixture', 'role_tag': 'backend'})
    assert response.status_code == 201, response.text
    row = response.json()
    assert row['parse_source'] == 'local'
    assert row['parsed']
    assert api.get(f'/resumes/{row["id"]}', headers=headers[1]).status_code == 404
    assert api.patch(f'/resumes/{row["id"]}/primary', headers=headers[0]).status_code == 200
    assert api.post(f'/resumes/{row["id"]}/confirm', headers=headers[0], json={'fields': {'skills': ['Python']}}).status_code == 200
    assert api.post('/ats/check', headers=headers[0], json={'resume_id': row['id'], 'jd_text': 'Python developer'}).status_code == 200
    assert api.post('/resumes', headers=headers[0], files={'file': ('fixture.exe', b'bad', 'application/octet-stream')}).status_code == 415
    assert api.delete(f'/resumes/{row["id"]}', headers=headers[0]).status_code == 204
    assert api.get('/resumes', headers=headers[0]).json() == []


def test_telegram_link_private_one_time_webhook_and_delivery(personal, monkeypatch):
    api, headers, users = personal
    monkeypatch.setenv('TELEGRAM_BOT_USERNAME', 'fixture_bot')
    sent = []
    monkeypatch.setattr(free_features, 'telegram_call', lambda method, body: sent.append((method, body)))
    link = api.get('/telegram/deep-link', headers=headers[0])
    assert link.status_code == 200
    token = link.json()['deep_link'].split('start=')[1]
    assert len(token) <= 64
    update = {'message': {'text': '/start ' + token, 'chat': {'type': 'private', 'id': 12345}}}
    assert api.post('/telegram/webhook', json=update).status_code == 403
    webhook_headers = {'X-Telegram-Bot-Api-Secret-Token': free_features.webhook_secret()}
    assert api.post('/telegram/webhook', headers=webhook_headers, json=update).status_code == 200
    assert api.get('/telegram/status', headers=headers[0]).json()['connected'] is True
    assert api.get('/telegram/status', headers=headers[1]).json()['connected'] is False
    assert api.post('/telegram/webhook', headers=webhook_headers, json=update).status_code == 200
    assert len(sent) == 1
    assert api.post('/telegram/test', headers=headers[0]).status_code == 200
    assert sent[-1][1]['chat_id'] == '12345'
    assert api.post('/telegram/disconnect', headers=headers[0]).status_code == 200
    assert api.get('/telegram/status', headers=headers[0]).json()['connected'] is False


def test_unpaid_routes_and_dashboard_support(personal):
    api, headers, _ = personal
    for path in ('/career/strategy', '/career/analytics', '/notifications/preferences', '/profile/search-settings'):
        response = api.get(path, headers=headers[0])
        assert response.status_code == 200, (path, response.text)
    for path in ('/billing/checkout', '/applications/1/generate-resume', '/applications/1/generate-cover-letter'):
        assert api.post(path, headers=headers[0], json={}).status_code == 403


def test_cookie_csrf_protection(personal, monkeypatch):
    api, headers, _ = personal
    monkeypatch.setenv('CORS_ORIGINS', 'https://careeros-demo-ui-nobi.azurewebsites.net')
    api.cookies.set('careeros_at', headers[0]['Authorization'].removeprefix('Bearer '))
    assert api.put('/profile', json={'title': 'Bad'}, headers={'Origin': 'https://untrusted.example'}).status_code == 403
    assert api.put('/profile', json={'title': 'Good'}, headers={'Origin': 'https://careeros-demo-ui-nobi.azurewebsites.net'}).status_code == 200


def test_pdf_and_docx_uploads(personal, monkeypatch, tmp_path):
    from docx import Document
    from src.api.routes import resumes
    api, headers, _ = personal
    monkeypatch.setattr(resumes, 'DATA_ROOT', tmp_path)
    doc = Document()
    doc.add_paragraph('Test Candidate\nSkills: Python, SQL\nExperience: sample software project')
    buffer = io.BytesIO()
    doc.save(buffer)
    response = api.post('/resumes', headers=headers[0], files={'file': ('fixture.docx', buffer.getvalue(), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')})
    assert response.status_code == 201, response.text
    stream = b'BT /F1 12 Tf 72 720 Td (Test Candidate - Skills Python SQL) Tj ET'
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'\nendstream']
    raw = b'%PDF-1.4\n'
    offsets = [0]
    for index, body in enumerate(objects, 1):
        offsets.append(len(raw))
        raw += f'{index} 0 obj\n'.encode() + body + b'\nendobj\n'
    xref = len(raw)
    raw += b'xref\n0 6\n0000000000 65535 f \n' + b''.join(f'{offset:010d} 00000 n \n'.encode() for offset in offsets[1:])
    raw += b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n' + str(xref).encode() + b'\n%%EOF\n'
    response = api.post('/resumes', headers=headers[0], files={'file': ('fixture.pdf', raw, 'application/pdf')})
    assert response.status_code == 201, response.text
    assert response.json()['parsed']
    assert api.post('/resumes', headers=headers[0], files={'file': ('broken.pdf', b'%PDF broken', 'application/pdf')}).status_code == 415
    assert api.post('/resumes', headers=headers[0], files={'file': ('bad.txt', b'\xff\xfe', 'text/plain')}).status_code == 415


def test_resume_storage_limit(personal, monkeypatch, tmp_path):
    from src.api.routes import resumes
    from src.models.resume import Resume
    api, headers, users = personal
    monkeypatch.setattr(resumes, 'DATA_ROOT', tmp_path)
    with free_demo.create_session() as db:
        for index in range(20):
            db.add(Resume(user_id=users[0], storage_path=str(tmp_path / str(index)), sha256=str(index), original_filename=f'{index}.txt'))
        db.commit()
    assert api.post('/resumes', headers=headers[0], files={'file': ('fixture.txt', b'Test Candidate Python developer', 'text/plain')}).status_code == 413
