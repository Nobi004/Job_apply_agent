"""Tests for Outreach Generator and Message Style Analyzer."""
import pytest
from src.networking.outreach import (
    OutreachGenerator,
    OutreachContext,
    GeneratedMessage,
    OutreachType,
)
from src.networking.message_style import WritingStyleAnalyzer, StyleProfile


class TestWritingStyleAnalyzer:
    def test_analyze_empty_messages(self):
        analyzer = WritingStyleAnalyzer()
        profile = analyzer.analyze([])
        assert profile.tone == "professional"
        assert profile.formality_score == 0.5

    def test_analyze_professional_messages(self):
        analyzer = WritingStyleAnalyzer()
        messages = [
            "Dear John, I am writing to express my interest in the position.",
            "Thank you for your time and consideration. Sincerely, Applicant.",
            "I have extensive experience in software engineering.",
        ]
        profile = analyzer.analyze(messages)
        assert profile.formality_score >= 0.5
        assert "professional" in profile.tone or profile.tone == "professional"

    def test_analyze_casual_messages(self):
        analyzer = WritingStyleAnalyzer()
        messages = [
            "Hey! Just wanted to reach out about the role.",
            "Thanks so much! Looking forward to chatting.",
            "Cheers!",
        ]
        profile = analyzer.analyze(messages)
        assert profile.formality_score < 0.5

    def test_analyze_warm_messages(self):
        analyzer = WritingStyleAnalyzer()
        messages = [
            "I'm excited about this opportunity!",
            "I love what your team is building.",
            "Looking forward to connecting!",
        ]
        profile = analyzer.analyze(messages)
        assert profile.tone == "warm"

    def test_detect_emoji_usage(self):
        analyzer = WritingStyleAnalyzer()
        messages = ["Hello! 👋", "Thanks! 🙏", "Great work! ✨"]
        profile = analyzer.analyze(messages)
        assert profile.uses_emoji is True

    def test_no_emoji(self):
        analyzer = WritingStyleAnalyzer()
        messages = ["Hello!", "Thanks!", "Great work!"]
        profile = analyzer.analyze(messages)
        assert profile.uses_emoji is False

    def test_question_frequency(self):
        analyzer = WritingStyleAnalyzer()
        messages = [
            "Hello, are you available?",
            "Thanks for your time.",
            "Would you like to connect?",
        ]
        profile = analyzer.analyze(messages)
        assert profile.question_frequency > 0.5

    def test_common_openers(self):
        analyzer = WritingStyleAnalyzer()
        messages = [
            "Hi John, thanks for reaching out.",
            "Hi Jane, I wanted to connect.",
            "Hello there, hope you're well.",
        ]
        profile = analyzer.analyze(messages)
        assert len(profile.common_openers) > 0

    def test_vocabulary_complexity(self):
        analyzer = WritingStyleAnalyzer()
        simple_messages = ["Hi there, thanks!"]
        complex_messages = [
            "I have extensive experience in machine learning and artificial intelligence."
        ]

        simple_profile = analyzer.analyze(simple_messages)
        complex_profile = analyzer.analyze(complex_messages)

        assert complex_profile.vocabulary_complexity > simple_profile.vocabulary_complexity


class TestOutreachGenerator:
    def test_generate_recruiter_intro(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.RECRUITER_INTRO,
            contact_name="Sarah",
            company="Google",
            job_title="AI Engineer",
            user_name="Nobi",
            user_title="AI Engineer",
        )
        message = generator.generate(context)

        assert message.body
        assert "Sarah" in message.body
        assert "Google" in message.body
        assert "AI Engineer" in message.body
        assert "Nobi" in message.body
        assert message.outreach_type == OutreachType.RECRUITER_INTRO

    def test_generate_hiring_manager(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.HIRING_MANAGER,
            contact_name="John",
            company="Meta",
            job_title="ML Engineer",
            user_name="Nobi",
            shared_interests=["large language models"],
        )
        message = generator.generate(context)

        assert "John" in message.body
        assert "Meta" in message.body
        assert "large language models" in message.body

    def test_generate_connection_request(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.CONNECTION_REQUEST,
            contact_name="Alice",
            company="OpenAI",
            shared_interests=["AI research"],
            user_name="Nobi",
            user_title="AI Engineer",
        )
        message = generator.generate(context)

        assert "Alice" in message.body
        assert "OpenAI" in message.body

    def test_generate_follow_up(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.FOLLOW_UP,
            contact_name="Bob",
            company="Amazon",
            job_title="Data Scientist",
            user_name="Nobi",
        )
        message = generator.generate(context)

        assert "follow up" in message.body.lower()
        assert "Bob" in message.body

    def test_generate_thank_you(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.THANK_YOU,
            contact_name="Carol",
            company="Apple",
            job_title="Software Engineer",
            user_name="Nobi",
        )
        message = generator.generate(context)

        assert "thank" in message.body.lower()
        assert "Carol" in message.body

    def test_generate_referral_request(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.REFERRAL_REQUEST,
            contact_name="Dave",
            company="Netflix",
            job_title="Backend Engineer",
            user_name="Nobi",
            user_title="Software Engineer",
        )
        message = generator.generate(context)

        assert "referral" in message.body.lower()
        assert "Dave" in message.body

    def test_generate_informational(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.INFORMATIONAL,
            contact_name="Eve",
            company="Tesla",
            shared_interests=["autonomous vehicles"],
            user_name="Nobi",
            user_title="AI Engineer",
        )
        message = generator.generate(context)

        assert "informational" in message.body.lower()
        assert "Eve" in message.body

    def test_personalization_score(self):
        generator = OutreachGenerator()
        context_no_personal = OutreachContext(
            outreach_type=OutreachType.RECRUITER_INTRO,
            contact_name="Test",
        )
        context_full_personal = OutreachContext(
            outreach_type=OutreachType.RECRUITER_INTRO,
            contact_name="Test",
            company="Google",
            shared_interests=["AI"],
            mutual_connections=["John"],
            notes="Met at conference",
            contact_role="Recruiter",
        )

        score_low = generator.generate(context_no_personal).personalization_score
        score_high = generator.generate(context_full_personal).personalization_score

        assert score_high > score_low

    def test_suggestions_when_incomplete(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.RECRUITER_INTRO,
            contact_name="Test",
        )
        message = generator.generate(context)

        assert len(message.suggestions) > 0

    def test_fewer_suggestions_when_complete(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.RECRUITER_INTRO,
            contact_name="Test",
            company="Google",
            shared_interests=["AI"],
            mutual_connections=["John"],
            notes="Met at conference",
            contact_role="Recruiter",
        )
        message = generator.generate(context)

        assert len(message.suggestions) <= 2

    def test_subject_line(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.RECRUITER_INTRO,
            contact_name="Test",
            company="Google",
            job_title="AI Engineer",
        )
        message = generator.generate(context)

        assert message.subject is not None
        assert "AI Engineer" in message.subject
        assert "Google" in message.subject

    def test_follow_up_subject(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.FOLLOW_UP,
            contact_name="Test",
            company="Meta",
            job_title="ML Engineer",
        )
        message = generator.generate(context)

        assert message.subject is not None
        assert "Following Up" in message.subject

    def test_with_style_profile(self):
        analyzer = WritingStyleAnalyzer()
        messages = [
            "Hey! Just wanted to reach out about the role. Cheers!",
            "Thanks so much! Looking forward to chatting.",
        ]
        profile = analyzer.analyze(messages)

        generator = OutreachGenerator()
        generator.set_style_profile(profile)

        context = OutreachContext(
            outreach_type=OutreachType.RECRUITER_INTRO,
            contact_name="Test",
            company="Google",
            job_title="AI Engineer",
            user_name="Nobi",
        )
        message = generator.generate(context)

        assert message.tone == "warm" or message.tone == "casual"

    def test_learn_from_messages(self):
        generator = OutreachGenerator()
        messages = [
            "Hey! Just wanted to reach out. Cheers!",
            "Thanks so much! Looking forward to it.",
        ]
        profile = generator.learn_from_messages(messages)

        assert profile is not None
        assert generator._style_profile is not None

    def test_default_fallback_template(self):
        generator = OutreachGenerator()
        context = OutreachContext(
            outreach_type=OutreachType.RECRUITER_INTRO,
            contact_name="Test",
        )
        message = generator.generate(context)

        assert message.body
        assert "Test" in message.body
