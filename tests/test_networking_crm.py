"""Tests for Networking CRM, Contact Discovery, and LinkedIn Parser."""
import pytest
from src.db import init_models, create_session
from src.models.networking import Contact, OutreachMessage
from src.networking.crm import NetworkingCRM
from src.networking.discovery import ContactDiscovery, DiscoveredContact
from src.networking.linkedin_parser import LinkedInParser, LinkedInProfile


@pytest.fixture
def net_session():
    # Drop and recreate all tables to ensure fresh schema
    from src.models.base import Base
    from src.db import get_engine
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    session = create_session()

    # Clean up test contacts
    session.query(OutreachMessage).filter(
        OutreachMessage.contact_id.in_(
            session.query(Contact.id).filter(Contact.notes.like("%test%"))
        )
    ).delete(synchronize_session="fetch")
    session.query(Contact).filter(Contact.notes.like("%test%")).delete(
        synchronize_session="fetch"
    )
    session.commit()

    yield session
    session.close()


class TestNetworkingCRM:
    def test_add_contact(self, net_session):
        crm = NetworkingCRM(net_session, user_id=1)
        contact = crm.add_contact(
            name="John Doe",
            role="recruiter",
            company_name="Google",
            notes="test",
        )

        assert contact.id is not None
        assert contact.name == "John Doe"
        assert contact.role == "recruiter"
        assert contact.company_name == "Google"

    def test_get_contact(self, net_session):
        crm = NetworkingCRM(net_session, user_id=1)
        contact = crm.add_contact(name="Jane Smith", role="engineer", notes="test")
        fetched = crm.get_contact(contact.id)

        assert fetched is not None
        assert fetched.name == "Jane Smith"

    def test_update_contact(self, net_session):
        crm = NetworkingCRM(net_session, user_id=1)
        contact = crm.add_contact(name="Old Name", notes="test")
        updated = crm.update_contact(contact.id, name="New Name")

        assert updated.name == "New Name"

    def test_delete_contact(self, net_session):
        crm = NetworkingCRM(net_session, user_id=1)
        contact = crm.add_contact(name="Delete Me", notes="test")
        assert crm.delete_contact(contact.id) is True
        assert crm.get_contact(contact.id) is None

    def test_list_contacts(self, net_session):
        crm = NetworkingCRM(net_session, user_id=1)
        crm.add_contact(name="Alice", role="recruiter", company_name="Google", notes="test")
        crm.add_contact(name="Bob", role="engineer", company_name="Meta", notes="test")

        all_contacts = crm.list_contacts()
        assert len(all_contacts) >= 2

        google_contacts = crm.list_contacts(company_name="Google")
        assert all(c.company_name == "Google" for c in google_contacts)

    def test_search_contacts(self, net_session):
        crm = NetworkingCRM(net_session, user_id=1)
        crm.add_contact(name="Alice Recruiter", role="recruiter", notes="test")
        crm.add_contact(name="Bob Engineer", role="engineer", notes="test")

        results = crm.search_contacts("Alice")
        assert len(results) >= 1
        assert any("Alice" in c.name for c in results)

    def test_record_outreach(self, net_session):
        crm = NetworkingCRM(net_session, user_id=1)
        contact = crm.add_contact(name="Test Person", notes="test")
        message = crm.record_outreach(
            contact_id=contact.id,
            message_type="recruiter_intro",
            subject="AI Engineer Role",
            body="Hi, I'm interested in the AI Engineer role.",
            status="sent",
        )

        assert message.id is not None
        assert message.status == "sent"
        assert contact.last_contacted_at is not None

    def test_get_outreach_history(self, net_session):
        crm = NetworkingCRM(net_session, user_id=1)
        contact = crm.add_contact(name="History Test", notes="test")
        crm.record_outreach(
            contact_id=contact.id,
            message_type="recruiter_intro",
            subject="Test",
            body="Test message",
        )

        history = crm.get_outreach_history(contact.id)
        assert len(history) >= 1

    def test_get_networking_stats(self, net_session):
        crm = NetworkingCRM(net_session, user_id=1)
        crm.add_contact(name="Stats Person", role="recruiter", notes="test")

        stats = crm.get_networking_stats()
        assert "total_contacts" in stats
        assert "by_role" in stats
        assert stats["total_contacts"] >= 1


class TestLinkedInParser:
    def test_parse_url(self):
        parser = LinkedInParser()
        profile = parser.parse_url("https://www.linkedin.com/in/john-doe/")
        assert profile is not None
        assert "John" in profile.name

    def test_parse_url_invalid(self):
        parser = LinkedInParser()
        assert parser.parse_url("https://google.com") is None
        assert parser.parse_url("") is None

    def test_parse_headline(self):
        parser = LinkedInParser()
        profile = parser.parse_headline("Senior AI Engineer at Google")
        assert profile.role == "Senior AI Engineer"
        assert profile.company == "Google"

    def test_parse_headline_pipe(self):
        parser = LinkedInParser()
        profile = parser.parse_headline("Recruiter | Meta")
        assert profile.role == "Recruiter"
        assert profile.company == "Meta"

    def test_infer_contact_type(self):
        parser = LinkedInParser()
        profile = LinkedInProfile(role="Recruiter")
        assert parser.infer_contact_type(profile) == "recruiter"

        profile = LinkedInProfile(role="Engineering Manager")
        assert parser.infer_contact_type(profile) == "hiring_manager"

        profile = LinkedInProfile(role="Software Engineer")
        assert parser.infer_contact_type(profile) == "engineer"


class TestContactDiscovery:
    def test_discover_from_job_description(self):
        discovery = ContactDiscovery()
        desc = """
        Apply to this role. Contact: Sarah Johnson for questions.
        Email hr@company.com for more info.
        """
        contacts = discovery.discover_from_job_description(desc, "TestCo")

        assert len(contacts) >= 1
        companies = [c.company for c in contacts]
        assert "TestCo" in companies

    def test_discover_from_linkedin(self):
        discovery = ContactDiscovery()
        contact = discovery.discover_from_linkedin(
            "https://www.linkedin.com/in/jane-recruiter/"
        )

        assert contact is not None
        assert contact.linkedin_url
        assert contact.source == "linkedin"

    def test_parse_bulk_contacts(self):
        discovery = ContactDiscovery()
        text = """
        John Smith, Recruiter, Google
        Jane Doe - Engineering Manager at Meta
        alice@company.com
        """
        contacts = discovery.parse_bulk_contacts(text, default_company="Unknown")

        assert len(contacts) >= 2
