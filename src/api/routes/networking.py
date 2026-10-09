"""Networking routes."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...networking.crm import NetworkingCRM
from ...networking.followup import FollowUpEngine
from ...networking.interview_prep import InterviewPrepEngine
from ...networking.outreach import OutreachContext, OutreachGenerator, OutreachType
from ..deps import get_current_user_id, get_db
from ..schemas.networking import (
    ContactCreate,
    ContactResponse,
    FollowUpCreate,
    FollowUpResponse,
    InterviewPrepResponse,
    OutreachRequest,
    OutreachResponse,
)

router = APIRouter(prefix="/networking", tags=["networking"])


def get_crm(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> NetworkingCRM:
    return NetworkingCRM(db, user_id=user_id)


def _contact_response(c) -> ContactResponse:
    return ContactResponse(
        id=c.id,
        name=c.name,
        role=c.role,
        company_name=c.company_name,
        email=c.email,
        linkedin_url=c.linkedin_url,
        notes=c.notes,
        discovery_source=c.discovery_source,
        last_contacted_at=c.last_contacted_at,
        created_at=c.created_at,
    )


@router.get("/contacts", response_model=List[ContactResponse])
def list_contacts(
    company: str = Query(None),
    crm: NetworkingCRM = Depends(get_crm),
):
    """List contacts for current user."""
    contacts = crm.list_contacts(company_name=company)
    return [_contact_response(c) for c in contacts]


@router.post("/contacts", response_model=ContactResponse, status_code=201)
def create_contact(
    data: ContactCreate,
    crm: NetworkingCRM = Depends(get_crm),
):
    """Create a new contact for current user."""
    contact = crm.add_contact(
        name=data.name,
        role=data.role or "",
        company_name=data.company_name or "",
        email=data.email or "",
        linkedin_url=data.linkedin_url or "",
        notes=data.notes or "",
    )
    return _contact_response(contact)


@router.get("/contacts/{contact_id}", response_model=ContactResponse)
def get_contact(
    contact_id: int,
    user_id: int = Depends(get_current_user_id),
    crm: NetworkingCRM = Depends(get_crm),
):
    """Get contact by ID (must belong to current user)."""
    contact = crm.get_contact(contact_id)
    if not contact or contact.user_id != user_id:
        raise HTTPException(status_code=404, detail="Contact not found")
    return _contact_response(contact)


@router.delete("/contacts/{contact_id}", status_code=204)
def delete_contact(
    contact_id: int,
    user_id: int = Depends(get_current_user_id),
    crm: NetworkingCRM = Depends(get_crm),
):
    """Delete a contact (must belong to current user)."""
    contact = crm.get_contact(contact_id)
    if not contact or contact.user_id != user_id:
        raise HTTPException(status_code=404, detail="Contact not found")
    crm.delete_contact(contact_id)


@router.post("/outreach/generate", response_model=OutreachResponse)
def generate_outreach(data: OutreachRequest):
    """Generate outreach message (stateless, no user scoping needed)."""
    try:
        outreach_type = OutreachType(data.outreach_type)
    except ValueError:
        outreach_type = OutreachType.RECRUITER_INTRO

    generator = OutreachGenerator()
    context = OutreachContext(
        outreach_type=outreach_type,
        contact_name=data.contact_name,
        company=data.company,
        job_title=data.job_title,
    )
    result = generator.generate(context)
    return OutreachResponse(
        subject=result.subject,
        body=result.body,
        outreach_type=str(result.outreach_type.value)
        if hasattr(result.outreach_type, "value")
        else str(result.outreach_type),
        tone=result.tone,
        personalization_score=result.personalization_score,
        suggestions=result.suggestions,
    )


@router.get("/followups", response_model=List[FollowUpResponse])
def list_followups(
    status: str = Query("pending"),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """List follow-up schedules for current user."""
    from ...models.networking import FollowUpSchedule

    query = db.query(FollowUpSchedule).filter(
        FollowUpSchedule.user_id == user_id,
        FollowUpSchedule.status == status,
    )
    followups = query.all()
    return [FollowUpResponse.model_validate(f.__dict__) for f in followups]


@router.post("/followups", response_model=FollowUpResponse, status_code=201)
def create_followup(
    data: FollowUpCreate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Create a follow-up schedule for current user (contact must be owned)."""
    if data.contact_id:
        from ...models.networking import Contact

        owned = db.query(Contact).filter(Contact.id == data.contact_id, Contact.user_id == user_id).first()
        if not owned:
            raise HTTPException(status_code=404, detail="Contact not found")
    engine = FollowUpEngine()
    from ...networking.followup import FollowUpPriority

    followup = engine.schedule_followup(
        contact_id=data.contact_id,
        contact_name=data.contact_name,
        company=data.company or "",
        job_title=data.job_title or "",
        priority=FollowUpPriority(data.priority),
        notes=data.notes,
    )
    from ...models.networking import FollowUpSchedule

    schedule = FollowUpSchedule(
        user_id=user_id,
        contact_id=data.contact_id or 0,
        contact_name=data.contact_name,
        company=data.company,
        job_title=data.job_title,
        priority=data.priority,
        scheduled_date=followup.scheduled_date,
        notes=data.notes,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return FollowUpResponse.model_validate(schedule.__dict__)


@router.post("/interview-prep", response_model=InterviewPrepResponse)
def generate_interview_prep(
    data: dict,
    user_id: int = Depends(get_current_user_id),
):
    """Generate interview prep kit."""
    engine = InterviewPrepEngine()
    kit = engine.generate_prep_kit(
        company=data.get("company", ""),
        role=data.get("role", ""),
        is_ai_role=any(term in data.get('role', '').lower() for term in ('machine learning', 'ai ', 'ml ', 'data scientist')),
    )
    behavioral = [q for q in kit.questions if q.category.value == "behavioral"]
    technical = [q for q in kit.questions if q.category.value == "technical"]
    return InterviewPrepResponse(
        company=kit.company,
        role=kit.role,
        behavioral_count=len(behavioral),
        technical_count=len(technical),
        technical_topics=kit.technical_topics[:5],
        checklist_count=len(kit.preparation_checklist),
        tips_count=len(kit.day_of_tips),
        questions=[{'question': q.question, 'category': q.category.value, 'answer_framework': q.answer_framework, 'key_points': q.key_points} for q in kit.questions],
        checklist=kit.preparation_checklist,
        day_of_tips=kit.day_of_tips,
    )
