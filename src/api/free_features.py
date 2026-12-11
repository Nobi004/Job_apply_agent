"""Free personal features: public job feed and authenticated Telegram webhook.

No AI provider, paid scraper, external storage or continuously running worker.
"""

import hashlib
import hmac
import html
import json
import os
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone

import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, Text
from sqlalchemy.orm import Session

from ..models.base import Base
from ..models.candidate import CandidateProfile
from ..models.job import Job
from ..models.search_preferences import SearchPreferences
from ..models.search_run import SearchRun
from ..models.user import User
from ..models.user_telegram import UserTelegramConfig
from ..repositories.job_repo import JobRepository
from .deps import get_db, require_verified
from .routes.search import _upsert_job_state

router = APIRouter()
_feed_lock = threading.Lock()


class FreeFeedCache(Base):
    __tablename__ = 'free_feed_cache'
    id = Column(Integer, primary_key=True)
    fetched_at = Column(DateTime, nullable=False)
    payload = Column(Text, nullable=False)
    last_attempt_at = Column(DateTime, nullable=False)


class TelegramLink(Base):
    __tablename__ = 'free_telegram_links'
    token_hash = Column(Text, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime)


class FreeJobScore(Base):
    __tablename__ = 'free_job_scores'
    user_id = Column(Integer, ForeignKey('users.id'), primary_key=True)
    job_id = Column(Integer, ForeignKey('jobs_v2.id'), primary_key=True)
    score = Column(Float, nullable=False)


def private_user(user: User = Depends(require_verified)):
    if user.email == 'demo@example.com':
        raise HTTPException(403, 'Sign in with Google to use personal features.')
    return user


def public_jobs(db):
    """Cache Remotive globally for six hours: at most four upstream fetches/day."""
    with _feed_lock:
        cached = db.get(FreeFeedCache, 1)
        now = datetime.now(timezone.utc)
        if cached and cached.last_attempt_at.replace(tzinfo=timezone.utc) > now - timedelta(hours=6):
            if not cached.payload:
                raise HTTPException(503, 'The public feed is unavailable. Retry after the free feed refresh window.')
            return json.loads(cached.payload), True
        try:
            response = requests.get('https://remotive.com/api/remote-jobs', timeout=20)
            response.raise_for_status()
            rows = response.json()['jobs']
            if not isinstance(rows, list):
                raise ValueError('Invalid job feed')
        except (requests.RequestException, ValueError, KeyError):
            if cached is None:
                cached = FreeFeedCache(id=1, fetched_at=now, payload='')
                db.add(cached)
            cached.last_attempt_at = now
            db.commit()
            if cached.payload:
                return json.loads(cached.payload), True
            raise HTTPException(503, 'The public job feed is temporarily unavailable. Please try later.')
        rows = rows[:1000]
        if cached is None:
            cached = FreeFeedCache(id=1)
            db.add(cached)
        cached.fetched_at, cached.last_attempt_at, cached.payload = now, now, json.dumps(rows)
        db.commit()
        return rows, False


@router.post('/search/now')
def search_now(user: User = Depends(private_user), db: Session = Depends(get_db)):
    rows, cached = public_jobs(db)
    profile = db.query(CandidateProfile).filter_by(user_id=user.id).first()
    prefs = db.query(SearchPreferences).filter_by(user_id=user.id).first()
    if prefs is None:
        prefs = SearchPreferences(user_id=user.id, frequency='manual')
        db.add(prefs)
    terms = [t.strip().lower() for t in (prefs.keywords or (profile.title if profile else '') or '').split(',') if t.strip()]
    skills = [s.name.lower() for s in profile.skills] if profile else []
    ranked = []
    for item in rows:
        description = html.unescape(re.sub(r'<[^>]+>', ' ', item.get('description', '')))
        text = (item.get('title', '') + ' ' + description).lower()
        if terms and not any(t in text for t in terms):
            continue
        score = round(100 * sum(s in text for s in skills) / len(skills)) if skills else 70
        if score < (prefs.min_match_score or 0):
            continue
        ranked.append((score, item, description))
    ranked.sort(key=lambda row: row[0], reverse=True)
    run = SearchRun(user_id=user.id, started_at=datetime.now(timezone.utc), status='completed',
                    sources_attempted=1, sources_succeeded=1, jobs_discovered=len(rows),
                    jobs_after_dedup=len(rows), jobs_after_history_filter=len(ranked), jobs_matched=0)
    db.add(run)
    repo = JobRepository(db)
    for score, item, description in ranked[:max(1, min(prefs.max_results_per_search or 10, 30))]:
        url = item.get('url', '')
        if not url.startswith('https://remotive.com/'):
            continue
        job_id = repo.save({'url': url, 'title': item.get('title', ''), 'company': item.get('company_name', ''),
                            'location': item.get('candidate_required_location', ''), 'source': 'Remotive',
                            'description': description[:20000], 'tags': item.get('tags', []), 'match_score': score,
                            # Rule-based estimate: title hits a role term, and skill coverage.
                            'fit_breakdown': {'role_fit': 100 if any(t in item.get('title', '').lower() for t in terms) else 60,
                                              'skill_fit': score}})
        if job_id:
            _upsert_job_state(db, user.id, job_id)
            personal_score = db.get(FreeJobScore, (user.id, job_id))
            if personal_score is None:
                personal_score = FreeJobScore(user_id=user.id, job_id=job_id)
                db.add(personal_score)
            personal_score.score = score
            run.jobs_matched += 1
    now = datetime.now(timezone.utc)
    run.completed_at = now
    run.duration_ms = int((now - run.started_at).total_seconds() * 1000)
    prefs.frequency = 'manual'
    prefs.last_run_at, prefs.next_run_at = now, None
    db.commit()
    notification_note = ''
    telegram = db.query(UserTelegramConfig).filter_by(user_id=user.id, connected=True, notifications_enabled=True, digest_enabled=True).first()
    if telegram and run.jobs_matched:
        try:
            telegram_digest(user, db)
            run.jobs_notified = min(run.jobs_matched, 5)
            db.commit()
            notification_note = ' Telegram digest sent.'
        except HTTPException:
            notification_note = ' Telegram delivery failed; retry Send Digest from the Telegram page.'
    return {'status': 'completed', 'search_run_id': run.id, 'jobs_found': run.jobs_matched,
            'message': f'{run.jobs_matched} matching remote jobs from Remotive ({"cached feed" if cached else "refreshed feed"}). Listings are delayed by 24 hours; free searches run on demand.' + notification_note}


def telegram_call(method, body=None):
    token = os.getenv('TELEGRAM_BOT_TOKEN', '')
    if not token:
        raise HTTPException(503, 'Telegram bot is not configured.')
    try:
        response = requests.post(f'https://api.telegram.org/bot{token}/{method}', json=body or {}, timeout=15)
        result = response.json()
        if not result.get('ok'):
            raise ValueError('Telegram rejected request')
        return result['result']
    except (requests.RequestException, ValueError, KeyError):
        raise HTTPException(503, 'Telegram is temporarily unavailable. Please try again.')


def webhook_secret():
    return hmac.new(os.environ['JWT_SECRET_KEY'].encode(), b'careeros-telegram-webhook-v1', hashlib.sha256).hexdigest()


@router.get('/telegram/deep-link')
def telegram_link(user: User = Depends(private_user), db: Session = Depends(get_db)):
    username = os.getenv('TELEGRAM_BOT_USERNAME', '').lstrip('@')
    if not username:
        raise HTTPException(503, 'Telegram bot username is not configured.')
    token = secrets.token_urlsafe(24)
    db.query(TelegramLink).filter_by(user_id=user.id).delete()
    db.add(TelegramLink(token_hash=hashlib.sha256(token.encode()).hexdigest(), user_id=user.id,
                        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15)))
    db.commit()
    return {'deep_link': f'https://t.me/{username}?start={token}', 'bot_username': username,
            'instructions': 'Open Telegram and press Start within 15 minutes. Then refresh connection status here.'}


@router.get('/telegram/status')
def telegram_status(user: User = Depends(require_verified), db: Session = Depends(get_db)):
    config = db.query(UserTelegramConfig).filter_by(user_id=user.id).first()
    return {'connected': bool(config and config.connected), 'chat_id': config.chat_id if config else None,
            'notifications_enabled': config.notifications_enabled if config else True,
            'digest_enabled': config.digest_enabled if config else True,
            'connected_at': config.connected_at.isoformat() if config and config.connected_at else None, 'deep_link': None}


@router.post('/telegram/webhook')
async def telegram_webhook(request: Request, db: Session = Depends(get_db)):
    if not hmac.compare_digest(request.headers.get('x-telegram-bot-api-secret-token', ''), webhook_secret()):
        raise HTTPException(403, 'Invalid webhook authentication')
    update = await request.json()
    message = update.get('message', {})
    chat = message.get('chat', {})
    text = message.get('text', '')
    if chat.get('type') != 'private' or not text.startswith('/start '):
        return {'ok': True}
    token = text.split(' ', 1)[1].strip()
    link = db.get(TelegramLink, hashlib.sha256(token.encode()).hexdigest())
    now = datetime.now(timezone.utc)
    if not link or link.used_at or link.expires_at.replace(tzinfo=timezone.utc) < now:
        return {'ok': True}
    config = db.query(UserTelegramConfig).filter_by(user_id=link.user_id).first()
    if config is None:
        config = UserTelegramConfig(user_id=link.user_id)
        db.add(config)
    config.connected, config.chat_id, config.connected_at = True, str(chat['id']), now
    link.used_at = now
    db.commit()
    # Pressing Start requests this confirmation; no unsolicited broadcasts.
    telegram_call('sendMessage', {'chat_id': chat['id'], 'text': 'CareerOS connected. Searches you run can send free job notifications here. Turn notifications off in CareerOS Telegram settings whenever you want.'})
    return {'ok': True}


@router.post('/telegram/test')
def telegram_test(user: User = Depends(private_user), db: Session = Depends(get_db)):
    config = db.query(UserTelegramConfig).filter_by(user_id=user.id, connected=True).first()
    if not config:
        raise HTTPException(400, 'Connect Telegram first.')
    telegram_call('sendMessage', {'chat_id': config.chat_id, 'text': 'CareerOS test: your free Telegram connection is working.'})
    return {'status': 'sent'}


@router.post('/telegram/send-digest')
def telegram_digest(user: User = Depends(private_user), db: Session = Depends(get_db)):
    from ..models.user_job_state import UserJobState
    config = db.query(UserTelegramConfig).filter_by(user_id=user.id, connected=True).first()
    if not config:
        raise HTTPException(400, 'Connect Telegram first.')
    jobs = db.query(Job).join(UserJobState).filter(UserJobState.user_id == user.id, UserJobState.ignored.is_(False)).order_by(Job.id.desc()).limit(5).all()
    if not jobs:
        raise HTTPException(400, 'Run a search or save jobs first.')
    text = 'CareerOS job digest\n\n' + '\n\n'.join(f'{j.title}\n{j.company_name}\nSource: {j.source}\n{j.url}' for j in jobs)
    telegram_call('sendMessage', {'chat_id': config.chat_id, 'text': text[:4000]})
    return {'status': 'sent', 'jobs_count': len(jobs)}


@router.post('/telegram/disconnect')
def telegram_disconnect(user: User = Depends(private_user), db: Session = Depends(get_db)):
    config = db.query(UserTelegramConfig).filter_by(user_id=user.id).first()
    if config:
        config.connected, config.chat_id, config.connected_at = False, None, None
    db.query(TelegramLink).filter_by(user_id=user.id).delete()
    db.commit()
    return {'status': 'disconnected'}


@router.put('/telegram/settings')
def telegram_settings(data: dict, user: User = Depends(private_user), db: Session = Depends(get_db)):
    config = db.query(UserTelegramConfig).filter_by(user_id=user.id, connected=True).first()
    if not config:
        raise HTTPException(400, 'Connect Telegram first.')
    for key in ('notifications_enabled', 'digest_enabled'):
        if key in data:
            if not isinstance(data[key], bool):
                raise HTTPException(422, 'Notification settings must be boolean.')
            setattr(config, key, data[key])
    db.commit()
    return {'status': 'updated'}


@router.get('/career/analytics')
def career_analytics(user: User = Depends(require_verified), db: Session = Depends(get_db)):
    from ..career.analytics import CareerAnalytics
    return CareerAnalytics(db, user_id=user.id).get_overview()


@router.get('/career/strategy')
def career_strategy(user: User = Depends(require_verified), db: Session = Depends(get_db)):
    overview = career_analytics(user, db)
    return {'period_days': 90, 'overview': overview, 'insights': ['Build your profile and skills to personalize job matches.', 'Review each listing and apply through its original source.'],
            'source_breakdown': [], 'company_breakdown': [], 'trends': [], 'quality_correlation': {}, 'feature_weights': {},
            'improvement_suggestions': ['Use resume analysis to find missing job keywords.'],
            'timing_recommendation': {'best_days': [], 'best_hours': [], 'worst_days': [], 'worst_hours': [], 'best_period': '', 'note': 'No statistically reliable timing recommendation is available yet.'},
            'action_items': ['Run an on-demand search.', 'Save relevant jobs and prepare interview answers.']}
