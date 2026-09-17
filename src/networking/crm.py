"""Networking CRM — contact management and relationship tracking.

Provides CRUD operations on the Contact model with search, filtering,
and relationship tracking.
"""

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..models.networking import Contact, OutreachMessage

logger = logging.getLogger(__name__)


class NetworkingCRM:
    """Contact management and relationship tracking."""

    def __init__(self, session: Session, user_id: Optional[int] = None):
        self.session = session
        self._user_id = user_id

    def add_contact(
        self,
        name: str,
        role: str = "",
        email: str = "",
        linkedin_url: str = "",
        company_name: str = "",
        company_id: Optional[int] = None,
        notes: str = "",
        discovery_source: str = "manual",
    ) -> Contact:
        """
        Add a new contact.

        Args:
            name: Contact's full name.
            role: Role type (recruiter, hiring_manager, engineer, referral).
            email: Contact email.
            linkedin_url: LinkedIn profile URL.
            company_name: Company name (denormalized for quick access).
            company_id: FK to companies table.
            notes: Free-form notes.
            discovery_source: How the contact was found.

        Returns:
            Created Contact object.
        """
        contact = Contact(
            user_id=self._user_id,
            name=name,
            role=role,
            email=email,
            linkedin_url=linkedin_url,
            company_name=company_name,
            company_id=company_id,
            notes=notes,
            discovery_source=discovery_source,
        )
        self.session.add(contact)
        self.session.commit()
        logger.info(f"Added contact: {name} ({role}) at {company_name}")
        return contact

    def get_contact(self, contact_id: int) -> Optional[Contact]:
        """Get a contact by ID (user-scoped if user_id set)."""
        q = self.session.query(Contact).filter(Contact.id == contact_id)
        if self._user_id is not None:
            q = q.filter(Contact.user_id == self._user_id)
        return q.first()

    def update_contact(self, contact_id: int, **kwargs) -> Optional[Contact]:
        """Update contact fields (user-scoped)."""
        contact = self.get_contact(contact_id)
        if not contact:
            return None

        for key, value in kwargs.items():
            if hasattr(contact, key):
                setattr(contact, key, value)

        self.session.commit()
        return contact

    def delete_contact(self, contact_id: int) -> bool:
        """Delete a contact and their messages (atomic, user-scoped)."""
        q = self.session.query(Contact).filter(Contact.id == contact_id)
        if self._user_id is not None:
            q = q.filter(Contact.user_id == self._user_id)
        deleted = q.delete(synchronize_session=False)
        if deleted:
            self.session.commit()
            return True
        return False

    def list_contacts(
        self,
        company_name: Optional[str] = None,
        role: Optional[str] = None,
        limit: int = 50,
    ) -> List[Contact]:
        """List contacts with optional filters, scoped to user."""
        query = self.session.query(Contact)
        if self._user_id is not None:
            query = query.filter(Contact.user_id == self._user_id)

        if company_name:
            query = query.filter(Contact.company_name.ilike(f"%{company_name}%"))
        if role:
            query = query.filter(Contact.role == role)

        return query.order_by(Contact.created_at.desc()).limit(limit).all()

    def search_contacts(self, query: str) -> List[Contact]:
        """Search contacts by name, company, or notes (user-scoped)."""
        search = f"%{query}%"
        q = self.session.query(Contact).filter(
            or_(
                Contact.name.ilike(search),
                Contact.company_name.ilike(search),
                Contact.notes.ilike(search),
                Contact.role.ilike(search),
            )
        )
        if self._user_id is not None:
            q = q.filter(Contact.user_id == self._user_id)
        return q.order_by(Contact.created_at.desc()).limit(20).all()

    def get_contacts_for_company(self, company_name: str) -> List[Contact]:
        """Get all contacts at a specific company (user-scoped)."""
        q = self.session.query(Contact).filter(Contact.company_name.ilike(f"%{company_name}%"))
        if self._user_id is not None:
            q = q.filter(Contact.user_id == self._user_id)
        return q.order_by(Contact.role).all()

    def record_outreach(
        self,
        contact_id: int,
        message_type: str,
        subject: str,
        body: str,
        application_id: Optional[int] = None,
        status: str = "draft",
    ) -> OutreachMessage:
        """
        Record an outreach message to a contact.

        Args:
            contact_id: Contact to message.
            message_type: Type (recruiter_intro, referral_request, follow_up, thank_you).
            subject: Message subject.
            body: Message body.
            application_id: Related application.
            status: Message status.

        Returns:
            Created OutreachMessage.
        """
        message = OutreachMessage(
            contact_id=contact_id,
            application_id=application_id,
            message_type=message_type,
            subject=subject,
            body=body,
            status=status,
        )
        self.session.add(message)

        # Update contact's last_contacted_at
        contact = self.get_contact(contact_id)
        if contact:
            contact.last_contacted_at = datetime.now(timezone.utc)  # type: ignore[assignment]

        self.session.commit()
        return message

    def get_outreach_history(self, contact_id: int) -> List[OutreachMessage]:
        """Get all messages for a contact."""
        return (
            self.session.query(OutreachMessage)
            .filter(OutreachMessage.contact_id == contact_id)
            .order_by(OutreachMessage.created_at.desc())
            .all()
        )

    def get_pending_outreach(self) -> List[Dict]:
        """Get all outreach messages awaiting action."""
        messages = (
            self.session.query(OutreachMessage).filter(OutreachMessage.status.in_(["draft", "approved", "sent"])).all()
        )

        result = []
        for msg in messages:
            contact = self.get_contact(msg.contact_id)  # type: ignore[arg-type]
            result.append(
                {
                    "message": msg,
                    "contact": contact,
                    "days_since_sent": ((datetime.now(timezone.utc) - msg.sent_at).days if msg.sent_at else None),
                }
            )

        return result

    def get_networking_stats(self) -> Dict:
        """Get networking activity statistics (user-scoped)."""
        q = self.session.query(Contact)
        mq = self.session.query(OutreachMessage)
        if self._user_id is not None:
            q = q.filter(Contact.user_id == self._user_id)
            # OutreachMessage has no user_id — join via Contact
            mq = mq.join(Contact, OutreachMessage.contact_id == Contact.id).filter(
                Contact.user_id == self._user_id
            )
        total_contacts = q.count()

        by_role = {}
        for role in ["recruiter", "hiring_manager", "engineer", "referral"]:
            rq = self.session.query(Contact).filter(Contact.role == role)
            if self._user_id is not None:
                rq = rq.filter(Contact.user_id == self._user_id)
            count = rq.count()
            if count > 0:
                by_role[role] = count

        total_messages = mq.count()
        sent_messages = mq.filter(OutreachMessage.status == "sent").count()
        responded_messages = mq.filter(OutreachMessage.status == "responded").count()

        # Contacts not contacted in 30+ days
        stale_threshold = datetime.now(timezone.utc)
        from datetime import timedelta

        stale_threshold -= timedelta(days=30)
        sq = self.session.query(Contact).filter(
            or_(
                Contact.last_contacted_at.is_(None),
                Contact.last_contacted_at < stale_threshold,
            )
        )
        if self._user_id is not None:
            sq = sq.filter(Contact.user_id == self._user_id)
        stale_contacts = sq.count()

        return {
            "total_contacts": total_contacts,
            "by_role": by_role,
            "total_messages": total_messages,
            "sent_messages": sent_messages,
            "responded_messages": responded_messages,
            "response_rate": round(responded_messages / max(sent_messages, 1) * 100, 1),
            "stale_contacts": stale_contacts,
        }
