"""Dynamic outreach message generator.

Generates personalized outreach messages for different contexts:
- Recruiter outreach
- Hiring manager connection
- Follow-up messages
- Thank you notes

Uses writing style analysis and user profile to generate authentic messages.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from .message_style import StyleProfile, WritingStyleAnalyzer


class OutreachType(Enum):
    """Types of outreach messages."""
    RECRUITER_INTRO = "recruiter_intro"
    HIRING_MANAGER = "hiring_manager"
    CONNECTION_REQUEST = "connection_request"
    FOLLOW_UP = "follow_up"
    THANK_YOU = "thank_you"
    REFERRAL_REQUEST = "referral_request"
    INFORMATIONAL = "informational"


@dataclass
class OutreachContext:
    """Context for generating an outreach message."""
    outreach_type: OutreachType
    contact_name: str
    contact_role: Optional[str] = None
    company: Optional[str] = None
    job_title: Optional[str] = None
    job_url: Optional[str] = None
    mutual_connections: List[str] = field(default_factory=list)
    shared_interests: List[str] = field(default_factory=list)
    notes: Optional[str] = None
    user_name: Optional[str] = None
    user_title: Optional[str] = None


@dataclass
class GeneratedMessage:
    """A generated outreach message."""
    subject: Optional[str] = None
    body: str = ""
    outreach_type: OutreachType = OutreachType.RECRUITER_INTRO
    tone: str = "professional"
    personalization_score: float = 0.0
    suggestions: List[str] = field(default_factory=list)


class OutreachGenerator:
    """Generates personalized outreach messages."""

    TEMPLATES = {
        OutreachType.RECRUITER_INTRO: {
            "professional": (
                "Hi {contact_name},\n\n"
                "I'm reaching out because I came across the {job_title} position "
                "at {company} and I'm very interested in the opportunity.\n\n"
                "With my background in {user_title}, I believe I could be a strong "
                "fit for this role. I'd love to discuss how my experience aligns "
                "with what you're looking for.\n\n"
                "Would you be available for a brief call this week?\n\n"
                "Best regards,\n{user_name}"
            ),
            "warm": (
                "Hi {contact_name}!\n\n"
                "I hope you're doing well. I saw the {job_title} opening at {company} "
                "and got really excited about it.\n\n"
                "My experience in {user_title} seems like it could be a great match. "
                "I'd love to chat more about the role and the team.\n\n"
                "Do you have 15 minutes to connect this week?\n\n"
                "Looking forward to it!\n{user_name}"
            ),
        },
        OutreachType.HIRING_MANAGER: {
            "professional": (
                "Dear {contact_name},\n\n"
                "I'm writing to express my interest in the {job_title} position "
                "at {company}. Having followed your team's work, I'm impressed "
                "by {company}'s approach to {shared_interest}.\n\n"
                "My experience in {user_title} has prepared me well for this role. "
                "I'd welcome the opportunity to discuss how I can contribute "
                "to your team.\n\n"
                "Would you be open to a brief conversation?\n\n"
                "Sincerely,\n{user_name}"
            ),
            "warm": (
                "Hi {contact_name},\n\n"
                "I came across the {job_title} position at {company} and was "
                "impressed by what your team is building.\n\n"
                "As someone passionate about {shared_interest}, I'd love to learn "
                "more about the role and share how my background in {user_title} "
                "could add value.\n\n"
                "Would you have time for a quick chat?\n\n"
                "Best,\n{user_name}"
            ),
        },
        OutreachType.CONNECTION_REQUEST: {
            "professional": (
                "Hi {contact_name},\n\n"
                "I'd like to connect with you. I'm an {user_title} interested in "
                "{company}'s work in {shared_interest}.\n\n"
                "I'd be happy to share insights from my experience and learn "
                "about your perspective.\n\n"
                "Best regards,\n{user_name}"
            ),
            "casual": (
                "Hey {contact_name}!\n\n"
                "I noticed you're at {company} working on {shared_interest}. "
                "I'm in a similar space and would love to connect.\n\n"
                "Cheers,\n{user_name}"
            ),
        },
        OutreachType.FOLLOW_UP: {
            "professional": (
                "Hi {contact_name},\n\n"
                "I wanted to follow up on my previous message regarding the "
                "{job_title} position at {company}.\n\n"
                "I remain very interested in the opportunity and would love "
                "to discuss how my experience can benefit your team.\n\n"
                "Please let me know if there's a good time to connect.\n\n"
                "Best regards,\n{user_name}"
            ),
        },
        OutreachType.THANK_YOU: {
            "professional": (
                "Dear {contact_name},\n\n"
                "Thank you for taking the time to speak with me about the "
                "{job_title} position at {company}.\n\n"
                "I enjoyed learning more about the role and the team. "
                "The opportunity sounds exciting, and I believe my skills "
                "in {user_title} would be a strong match.\n\n"
                "Thank you again for your time and consideration.\n\n"
                "Best regards,\n{user_name}"
            ),
            "warm": (
                "Hi {contact_name},\n\n"
                "Thank you so much for the conversation today! I really enjoyed "
                "learning about the {job_title} role at {company}.\n\n"
                "The team sounds amazing, and I'm even more excited about the "
                "opportunity after our chat.\n\n"
                "Thanks again!\n{user_name}"
            ),
        },
        OutreachType.REFERRAL_REQUEST: {
            "professional": (
                "Hi {contact_name},\n\n"
                "I hope this message finds you well. I'm reaching out because "
                "I'm very interested in the {job_title} position at {company} "
                "and was wondering if you might be willing to provide a referral.\n\n"
                "I have extensive experience in {user_title} and believe I'd be "
                "a strong fit for the role.\n\n"
                "I'd be happy to share my resume and discuss the opportunity "
                "further. Thank you for considering my request.\n\n"
                "Best regards,\n{user_name}"
            ),
        },
        OutreachType.INFORMATIONAL: {
            "professional": (
                "Hi {contact_name},\n\n"
                "I'm an {user_title} exploring opportunities in {shared_interest} "
                "and would love to learn from your experience at {company}.\n\n"
                "Would you have 15-20 minutes for an informational interview? "
                "I'd greatly appreciate any insights you could share about "
                "the industry and your career path.\n\n"
                "Thank you for your time.\n\n"
                "Best regards,\n{user_name}"
            ),
        },
    }

    def __init__(self, style_analyzer: Optional[WritingStyleAnalyzer] = None):
        self.style_analyzer = style_analyzer or WritingStyleAnalyzer()
        self._style_profile: Optional[StyleProfile] = None

    def set_style_profile(self, profile: StyleProfile) -> None:
        """Set the user's writing style profile."""
        self._style_profile = profile

    def learn_from_messages(self, messages: List[str]) -> StyleProfile:
        """Analyze messages and set the style profile.

        Args:
            messages: List of past outreach messages.

        Returns:
            The analyzed StyleProfile.
        """
        self._style_profile = self.style_analyzer.analyze(messages)
        return self._style_profile

    def generate(self, context: OutreachContext) -> GeneratedMessage:
        """Generate an outreach message based on context.

        Args:
            context: The outreach context.

        Returns:
            GeneratedMessage with the composed message.
        """
        template = self._get_template(context)
        message_text = self._fill_template(template, context)

        if self._style_profile:
            message_text = self._adapt_to_style(message_text)

        subject = self._generate_subject(context)
        personalization_score = self._calculate_personalization(context)

        suggestions = self._generate_suggestions(context)

        return GeneratedMessage(
            subject=subject,
            body=message_text,
            outreach_type=context.outreach_type,
            tone=self._style_profile.tone if self._style_profile else "professional",
            personalization_score=personalization_score,
            suggestions=suggestions,
        )

    def _get_template(self, context: OutreachContext) -> str:
        """Get the appropriate template for the context."""
        templates = self.TEMPLATES.get(context.outreach_type, {})
        tone = self._style_profile.tone if self._style_profile else "professional"
        return templates.get(tone, templates.get("professional", ""))

    def _fill_template(self, template: str, context: OutreachContext) -> str:
        """Fill template placeholders with context values."""
        shared_interest = (
            context.shared_interests[0]
            if context.shared_interests
            else "innovation"
        )

        replacements = {
            "{contact_name}": context.contact_name or "there",
            "{contact_role}": context.contact_role or "",
            "{company}": context.company or "your company",
            "{job_title}": context.job_title or "the open position",
            "{user_name}": context.user_name or "Applicant",
            "{user_title}": context.user_title or "Software Engineer",
            "{shared_interest}": shared_interest,
        }

        result = template
        for placeholder, value in replacements.items():
            result = result.replace(placeholder, value)

        return result

    def _adapt_to_style(self, message: str) -> str:
        """Adapt message to match user's writing style."""
        if not self._style_profile:
            return message

        profile = self._style_profile

        if profile.uses_emoji:
            message = self._maybe_add_emoji(message)

        if profile.formality_score < 0.3:
            message = self._make_more_casual(message)
        elif profile.formality_score > 0.7:
            message = self._make_more_formal(message)

        return message

    def _maybe_add_emoji(self, message: str) -> str:
        """Add appropriate emoji if user uses them."""
        if "!" in message and not any(
            e in message for e in ["👋", "😊", "🚀", "✨"]
        ):
            lines = message.split("\n")
            for i, line in enumerate(lines):
                if line.strip() and line.strip().endswith("!"):
                    lines[i] = line.rstrip() + " 👋"
                    break
            return "\n".join(lines)
        return message

    def _make_more_casual(self, message: str) -> str:
        """Make message more casual."""
        replacements = {
            "I'm reaching out because": "I wanted to reach out because",
            "I'm writing to express": "I wanted to share",
            "I'd like to connect": "Would love to connect",
            "Sincerely": "Best",
            "Dear": "Hi",
        }
        for formal, casual in replacements.items():
            message = message.replace(formal, casual)
        return message

    def _make_more_formal(self, message: str) -> str:
        """Make message more formal."""
        replacements = {
            "Hi": "Dear",
            "Hey": "Dear",
            "Thanks": "Thank you",
            "Cheers": "Best regards",
        }
        for casual, formal in replacements.items():
            message = message.replace(casual, formal)
        return message

    def _generate_subject(self, context: OutreachContext) -> Optional[str]:
        """Generate email subject line."""
        if context.outreach_type == OutreachType.RECRUITER_INTRO:
            return f"Interest in {context.job_title or 'Open Position'} at {context.company or 'Your Company'}"
        elif context.outreach_type == OutreachType.FOLLOW_UP:
            return f"Following Up: {context.job_title or 'Application'} at {context.company or 'Your Company'}"
        elif context.outreach_type == OutreachType.THANK_YOU:
            return f"Thank You - {context.job_title or 'Interview'} at {context.company or 'Your Company'}"
        elif context.outreach_type == OutreachType.REFERRAL_REQUEST:
            return f"Referral Request: {context.job_title or 'Position'} at {context.company or 'Your Company'}"
        return None

    def _calculate_personalization(self, context: OutreachContext) -> float:
        """Calculate personalization score (0-1)."""
        score = 0.0
        if context.contact_name:
            score += 0.2
        if context.company:
            score += 0.2
        if context.shared_interests:
            score += 0.2
        if context.mutual_connections:
            score += 0.2
        if context.notes:
            score += 0.1
        if context.contact_role:
            score += 0.1
        return min(score, 1.0)

    def _generate_suggestions(self, context: OutreachContext) -> List[str]:
        """Generate suggestions for improving the message."""
        suggestions = []

        if not context.shared_interests:
            suggestions.append("Add shared interests or common ground to personalize")
        if not context.mutual_connections:
            suggestions.append("Mention mutual connections if any exist")
        if not context.notes:
            suggestions.append("Add a personal note based on their recent activity")
        if context.outreach_type in (
            OutreachType.RECRUITER_INTRO,
            OutreachType.HIRING_MANAGER,
        ):
            suggestions.append("Research the company's recent news for personalization")

        return suggestions
