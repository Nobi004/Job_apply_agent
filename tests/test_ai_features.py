"""Tests for Sprint 6B: AI-Powered Features.

All tests use mocked LLM — no real API calls.
"""
import os
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("LLM_MODEL", "test-model")


from src.ai.client import LLMClient, LLMResponse
from src.ai.features.cover_letter import AICoverLetterGenerator
from src.ai.features.resume import AIResumeBullets
from src.ai.features.qa import AIQuestionAnswerer
from src.ai.features.outreach import AIOutreachGenerator
from src.ai.features.interview import AIInterviewPrep
from src.ai.features.job_parser import AIJobParser
from src.ai.features.explainer import AIJobExplainer
from src.ai.orchestrator import AIOrchestrator


# ─────────────────────────────────────────────────────
# Mock LLM Client
# ─────────────────────────────────────────────────────

class MockLLMClient:
    """Mock LLM client that returns configurable responses."""

    def __init__(self, response_text="Mock AI response", should_fail=False):
        self.response_text = response_text
        self.should_fail = should_fail
        self.call_count = 0
        self.last_prompt = ""
        self.last_system = ""

    def generate(self, prompt, system=None, temperature=0.7, max_tokens=2000, **kwargs):
        self.call_count += 1
        self.last_prompt = prompt
        self.last_system = system or ""
        if self.should_fail:
            raise ConnectionError("Mock LLM failure")
        return LLMResponse(
            content=self.response_text,
            model="mock-model",
            provider="mock",
            tokens_used=50,
            prompt_tokens=20,
            completion_tokens=30,
            cost_usd=0.001,
        )

    def chat(self, messages, **kwargs):
        self.call_count += 1
        if self.should_fail:
            raise ConnectionError("Mock LLM failure")
        return LLMResponse(
            content=self.response_text,
            model="mock-model",
            provider="mock",
            tokens_used=50,
        )

    def is_available(self):
        return not self.should_fail


# ─────────────────────────────────────────────────────
# AICoverLetterGenerator
# ─────────────────────────────────────────────────────

class TestAICoverLetterGenerator:
    def _make_generator(self, response_text="Dear Hiring Manager,\n\nI am excited...", should_fail=False):
        llm = MockLLMClient(response_text, should_fail)
        return AICoverLetterGenerator(llm), llm

    def test_generate_basic(self):
        gen, llm = self._make_generator()
        job = {"title": "ML Engineer", "company": "Acme", "description": "Build AI systems"}
        profile = {"name": "John", "title": "AI Engineer", "years_experience": "1.5"}
        result = gen.generate(job, profile)
        assert result["source"] == "ai"
        assert "Dear Hiring Manager" in result["letter"]
        assert llm.call_count == 1

    def test_generate_with_skills(self):
        gen, llm = self._make_generator()
        job = {"title": "ML Engineer", "company": "Acme", "description": "Python, PyTorch"}
        profile = {"name": "John", "title": "AI Engineer"}
        result = gen.generate(job, profile, candidate_skills=["Python", "PyTorch", "LLMs"])
        assert result["source"] == "ai"

    def test_generate_with_experiences(self):
        gen, llm = self._make_generator()
        job = {"title": "ML Engineer", "company": "Acme", "description": "Build stuff"}
        profile = {"name": "John", "title": "AI Engineer"}
        experiences = [{"role": "AI Engineer", "company": "TechCo", "achievements": ["Built RAG system"]}]
        result = gen.generate(job, profile, candidate_experiences=experiences)
        assert result["source"] == "ai"

    def test_generate_fallback_on_error(self):
        gen, llm = self._make_generator(should_fail=True)
        job = {"title": "ML Engineer", "company": "Acme", "description": "Build AI"}
        profile = {"name": "John", "title": "AI Engineer"}
        result = gen.generate(job, profile)
        assert result["source"] == "fallback"
        assert "John" in result["letter"]
        assert "error" in result

    def test_build_profile_text(self):
        gen, _ = self._make_generator()
        profile = {"name": "John", "title": "ML Eng", "years_experience": "2", "location": "Remote"}
        experiences = [{"role": "AI Eng", "company": "Co", "achievements": ["Did stuff"]}]
        text = gen._build_profile_text(profile, experiences, ["Python", "PyTorch"])
        assert "John" in text
        assert "Python" in text
        assert "AI Eng" in text


# ─────────────────────────────────────────────────────
# AIResumeBullets
# ─────────────────────────────────────────────────────

class TestAIResumeBullets:
    def _make_generator(self, response_text="- Built RAG system\n- Optimized model inference\n- Led team", should_fail=False):
        llm = MockLLMClient(response_text, should_fail)
        return AIResumeBullets(llm), llm

    def test_generate_bullets(self):
        gen, llm = self._make_generator()
        exp = {"role": "AI Eng", "company": "Co", "achievements": ["Did stuff"]}
        result = gen.generate_bullets("Python, PyTorch required", exp)
        assert result["source"] == "ai"
        assert len(result["bullets"]) == 3
        assert "Built RAG system" in result["bullets"][0]

    def test_generate_bullets_fallback(self):
        gen, _ = self._make_generator(should_fail=True)
        exp = {"role": "AI Eng", "company": "Co", "achievements": ["Built systems"]}
        result = gen.generate_bullets("requirements", exp)
        assert result["source"] == "fallback"

    def test_tailor_summary(self):
        gen, llm = self._make_generator("AI Engineer with 1.5 years building production systems.")
        profile = {"title": "AI Engineer", "years_experience": "1.5", "skills": ["Python"], "location": "Remote"}
        result = gen.tailor_summary("ML Engineer role", profile)
        assert result["source"] == "ai"

    def test_parse_bullets(self):
        gen, _ = self._make_generator()
        content = "- First bullet\n- Second bullet\n- Third bullet"
        bullets = gen._parse_bullets(content, 3)
        assert len(bullets) == 3
        assert bullets[0] == "First bullet"

    def test_fallback_bullets(self):
        gen, _ = self._make_generator()
        exp = {"achievements": [{"description": "Built thing"}]}
        bullets = gen._fallback_bullets(exp)
        assert len(bullets) == 1
        assert "Built thing" in bullets[0]


# ─────────────────────────────────────────────────────
# AIQuestionAnswerer
# ─────────────────────────────────────────────────────

class TestAIQuestionAnswerer:
    def _make_generator(self, response_text="I am passionate about AI because...", should_fail=False):
        llm = MockLLMClient(response_text, should_fail)
        return AIQuestionAnswerer(llm), llm

    def test_answer_question(self):
        gen, llm = self._make_generator()
        bg = {"name": "John", "title": "AI Engineer", "years_experience": "1.5", "skills": ["Python"]}
        result = gen.answer_question("Why do you want to work here?", bg)
        assert result["source"] == "ai"
        assert "passionate" in result["answer"]

    def test_answer_with_job_context(self):
        gen, llm = self._make_generator()
        bg = {"name": "John", "title": "AI Engineer"}
        job = {"title": "ML Eng", "company": "Acme", "description": "Build LLMs"}
        result = gen.answer_question("Tell me about yourself", bg, job_context=job)
        assert result["source"] == "ai"

    def test_answer_fallback(self):
        gen, _ = self._make_generator(should_fail=True)
        bg = {"name": "John", "title": "AI Engineer"}
        result = gen.answer_question("Why this role?", bg)
        assert result["source"] == "fallback"
        assert "AI Engineer" in result["answer"]

    def test_answer_batch(self):
        gen, llm = self._make_generator()
        bg = {"name": "John", "title": "AI Engineer"}
        questions = [
            {"name": "q1", "question": "Why here?"},
            {"name": "q2", "question": "Tell me about yourself"},
        ]
        results = gen.answer_batch(questions, bg)
        assert len(results) == 2
        assert results[0]["field_name"] == "q1"

    def test_build_background(self):
        gen, _ = self._make_generator()
        bg = {
            "name": "John",
            "title": "AI Eng",
            "years_experience": "2",
            "skills": ["Python", "PyTorch"],
            "experiences": [{"role": "AI Eng", "company": "Co", "achievements": ["Built stuff"]}],
            "education": [{"degree": "MS CS", "institution": "MIT"}],
        }
        text = gen._build_background(bg)
        assert "John" in text
        assert "Python" in text
        assert "MIT" in text


# ─────────────────────────────────────────────────────
# AIOutreachGenerator
# ─────────────────────────────────────────────────────

class TestAIOutreachGenerator:
    def _make_generator(self, response_text="Hi Sarah,\n\nI noticed you're hiring...", should_fail=False):
        llm = MockLLMClient(response_text, should_fail)
        return AIOutreachGenerator(llm), llm

    def test_generate_message(self):
        gen, llm = self._make_generator()
        result = gen.generate_message(
            outreach_type="recruiter_intro",
            recipient_name="Sarah",
            company="Acme",
            job_title="ML Engineer",
        )
        assert result["source"] == "ai"
        assert "Sarah" in result["message"]

    def test_generate_message_with_context(self):
        gen, llm = self._make_generator()
        result = gen.generate_message(
            outreach_type="hiring_manager",
            recipient_name="Bob",
            company="TechCo",
            context="I saw your talk at NeurIPS",
            shared_interest="RAG systems",
            tone="warm",
        )
        assert result["source"] == "ai"

    def test_generate_message_fallback(self):
        gen, _ = self._make_generator(should_fail=True)
        result = gen.generate_message(
            outreach_type="recruiter_intro",
            recipient_name="Sarah",
            company="Acme",
        )
        assert result["source"] == "fallback"
        assert "Sarah" in result["message"]

    def test_generate_follow_up(self):
        gen, llm = self._make_generator()
        result = gen.generate_follow_up(
            original_context="Applied for ML Engineer",
            days_since=7,
            recipient_name="Sarah",
            company="Acme",
        )
        assert result["source"] == "ai"

    def test_extract_subject(self):
        gen, _ = self._make_generator()
        subject = gen._extract_subject("Connection - Acme Corp", "recruiter_intro")
        assert subject == "Connection - Acme Corp"


# ─────────────────────────────────────────────────────
# AIInterviewPrep
# ─────────────────────────────────────────────────────

class TestAIInterviewPrep:
    def _make_generator(self, response_text=None, should_fail=False):
        if response_text is None:
            response_text = (
                "Behavioral Questions:\n"
                "- Tell me about a time you built a production ML system\n"
                "- Describe a challenging project\n\n"
                "Technical Questions:\n"
                "- Explain RAG architecture\n\n"
                "Questions for Interviewer:\n"
                "- What does success look like?"
            )
        llm = MockLLMClient(response_text, should_fail)
        return AIInterviewPrep(llm), llm

    def test_generate_prep_kit(self):
        gen, llm = self._make_generator()
        result = gen.generate_prep_kit("ML Engineer", "Acme", skills=["Python", "PyTorch"])
        assert "behavioral_questions" in result
        assert "technical_questions" in result
        assert "questions_for_interviewer" in result
        assert len(result["behavioral_questions"]) >= 1

    def test_generate_prep_kit_fallback(self):
        gen, _ = self._make_generator(should_fail=True)
        result = gen.generate_prep_kit("ML Engineer", "Acme")
        assert len(result["behavioral_questions"]) >= 1
        assert len(result["questions_for_interviewer"]) >= 1

    def test_generate_behavioral_answers(self):
        gen, llm = self._make_generator("Situation: I was working on...\nTask: I needed to...")
        experiences = [{"role": "AI Eng", "company": "Co", "achievements": ["Built RAG"]}]
        results = gen.generate_behavioral_answers(
            ["Tell me about a challenging project"],
            experiences,
        )
        assert len(results) == 1
        assert results[0]["source"] == "ai"

    def test_parse_prep_kit(self):
        gen, _ = self._make_generator()
        content = (
            "Behavioral:\n- Tell me about yourself\n- Why this company?\n\n"
            "Technical:\n- Design a RAG system\n\n"
            "Questions:\n- What's the team culture?"
        )
        kit = gen._parse_prep_kit(content, "ML Eng", "Acme")
        assert len(kit["behavioral_questions"]) >= 1
        assert len(kit["technical_questions"]) >= 1


# ─────────────────────────────────────────────────────
# AIJobParser
# ─────────────────────────────────────────────────────

class TestAIJobParser:
    def _make_parser(self, response_text=None, should_fail=False):
        if response_text is None:
            response_text = '{"title": "ML Engineer", "company": "Acme", "location": "Remote", "salary_min": 150000, "salary_max": 200000, "experience_years": 3, "skills": ["Python", "PyTorch"], "benefits": ["Health"], "is_remote": true, "is_visa_sponsored": false, "employment_type": "full-time"}'
        llm = MockLLMClient(response_text, should_fail)
        return AIJobParser(llm), llm

    def test_parse_job(self):
        parser, llm = self._make_parser()
        result = parser.parse("ML Engineer at Acme. Python, PyTorch required.")
        assert result["title"] == "ML Engineer"
        assert result["company"] == "Acme"
        assert result["is_remote"] is True
        assert "Python" in result["skills"]

    def test_parse_fallback(self):
        parser, _ = self._make_parser(should_fail=True)
        result = parser.parse("Python ML Engineer remote position")
        assert result["is_remote"] is True
        assert "python" in result["skills"]

    def test_extract_skills(self):
        parser, llm = self._make_parser('["Python", "PyTorch", "AWS"]')
        result = parser.extract_skills("Need Python, PyTorch, AWS")
        assert result["source"] == "ai"
        assert "Python" in result["skills"]

    def test_extract_skills_fallback(self):
        parser, _ = self._make_parser(should_fail=True)
        result = parser.extract_skills("Python and PyTorch required")
        assert result["source"] == "fallback"
        assert "python" in result["skills"]

    def test_parse_json_response(self):
        parser, _ = self._make_parser()
        # Clean JSON
        result = parser._parse_json_response('{"title": "Test", "company": "Co"}')
        assert result["title"] == "Test"

        # JSON wrapped in markdown
        result = parser._parse_json_response('```json\n{"title": "Test"}\n```')
        assert result["title"] == "Test"

    def test_fallback_parse(self):
        parser, _ = self._make_parser()
        result = parser._fallback_parse("Python ML Engineer remote position with PyTorch")
        assert result["is_remote"] is True
        assert "python" in result["skills"]
        assert "pytorch" in result["skills"]


# ─────────────────────────────────────────────────────
# AIJobExplainer
# ─────────────────────────────────────────────────────

class TestAIJobExplainer:
    def _make_explainer(self, response_text="This is a strong match because...", should_fail=False):
        llm = MockLLMClient(response_text, should_fail)
        return AIJobExplainer(llm), llm

    def test_explain_match(self):
        explainer, llm = self._make_explainer()
        result = explainer.explain_match(
            job_title="ML Engineer",
            company="Acme",
            requirements="Python, PyTorch",
            candidate_skills=["Python", "PyTorch"],
            candidate_experience="1.5 years building AI systems",
            match_score=85,
        )
        assert "explanation" in result
        assert "strengths" in result

    def test_explain_match_fallback(self):
        explainer, _ = self._make_explainer(should_fail=True)
        result = explainer.explain_match(
            job_title="ML Engineer",
            company="Acme",
            requirements="Python",
            candidate_skills=["Python"],
            candidate_experience="1.5 years",
            match_score=85,
        )
        assert result["recommendation"] == "Strong match — apply immediately"

    def test_generate_priority_reason(self):
        explainer, llm = self._make_explainer("Strong Python match with ML experience")
        result = explainer.generate_application_priority_reason(
            "ML Engineer", "Acme", 85, ["Python", "PyTorch"]
        )
        assert "Strong Python match" in result

    def test_default_recommendation(self):
        explainer, _ = self._make_explainer()
        assert "Strong match" in explainer._default_recommendation(85)
        assert "Good match" in explainer._default_recommendation(65)
        assert "Moderate match" in explainer._default_recommendation(45)
        assert "Weak match" in explainer._default_recommendation(20)


# ─────────────────────────────────────────────────────
# AIOrchestrator
# ─────────────────────────────────────────────────────

class TestAIOrchestrator:
    def test_orchestrator_with_client(self):
        llm = MockLLMClient()
        orch = AIOrchestrator(llm_client=llm)
        assert orch.is_available()

    def test_orchestrator_properties(self):
        llm = MockLLMClient()
        orch = AIOrchestrator(llm_client=llm)
        assert orch.cover_letter is not None
        assert orch.resume is not None
        assert orch.qa is not None
        assert orch.outreach is not None
        assert orch.interview is not None
        assert orch.job_parser is not None
        assert orch.explainer is not None

    def test_orchestrator_health_check(self):
        llm = MockLLMClient()
        orch = AIOrchestrator(llm_client=llm)
        health = orch.health_check()
        assert health["llm_available"] is True
        assert health["provider"] == "MockLLMClient"

    def test_orchestrator_no_client(self):
        with patch("src.ai.orchestrator.create_client", side_effect=Exception("no config")):
            orch = AIOrchestrator()
            assert orch.llm is None
            assert not orch.is_available()

    def test_orchestrator_feature_caching(self):
        llm = MockLLMClient()
        orch = AIOrchestrator(llm_client=llm)
        cl1 = orch.cover_letter
        cl2 = orch.cover_letter
        assert cl1 is cl2  # Same instance


# ─────────────────────────────────────────────────────
# Integration: AI Features Work End-to-End
# ─────────────────────────────────────────────────────

class TestAIIntegration:
    def test_full_cover_letter_flow(self):
        llm = MockLLMClient(
            "Dear Hiring Manager,\n\n"
            "I am writing about the ML Engineer role at Acme. "
            "With 1.5 years building RAG systems and LLMs, "
            "I am excited to contribute.\n\n"
            "Best regards,\nJohn"
        )
        gen = AICoverLetterGenerator(llm)
        job = {"title": "ML Engineer", "company": "Acme", "description": "Build RAG systems"}
        profile = {"name": "John", "title": "AI Engineer", "years_experience": "1.5"}
        result = gen.generate(job, profile, candidate_skills=["Python", "RAG"])
        assert "Dear Hiring Manager" in result["letter"]
        assert result["source"] == "ai"

    def test_full_outreach_flow(self):
        llm = MockLLMClient(
            "Hi Sarah,\n\nI noticed Acme is hiring ML Engineers. "
            "I'd love to connect about the role.\n\nBest,\nJohn"
        )
        gen = AIOutreachGenerator(llm)
        result = gen.generate_message(
            outreach_type="recruiter_intro",
            recipient_name="Sarah",
            company="Acme",
            user_name="John",
            user_title="AI Engineer",
        )
        assert "Sarah" in result["message"]
        assert "Acme" in result["message"]

    def test_full_interview_prep_flow(self):
        llm = MockLLMClient(
            "Behavioral:\n- Tell me about building production AI\n\n"
            "Technical:\n- Explain RAG\n\n"
            "Questions:\n- What's the culture?"
        )
        prep = AIInterviewPrep(llm)
        kit = prep.generate_prep_kit("ML Engineer", "Acme", skills=["Python"])
        assert len(kit["behavioral_questions"]) >= 1
        assert len(kit["technical_questions"]) >= 1
