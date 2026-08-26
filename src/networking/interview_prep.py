"""Interview preparation engine.

Generates interview prep materials including:
- Common questions and answers
- Company research summaries
- Technical topic review
- Behavioral question frameworks
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class QuestionCategory(Enum):
    """Categories of interview questions."""
    BEHAVIORAL = "behavioral"
    TECHNICAL = "technical"
    SYSTEM_DESIGN = "system_design"
    CULTURE_FIT = "culture_fit"
    LEADERSHIP = "leadership"
    PROBLEM_SOLVING = "problem_solving"
    QUESTIONS_FOR_THEM = "questions_for_them"


@dataclass
class InterviewQuestion:
    """An interview question with suggested answer framework."""
    question: str
    category: QuestionCategory
    answer_framework: str
    key_points: List[str] = field(default_factory=list)
    example_answer: Optional[str] = None
    difficulty: str = "medium"  # easy, medium, hard


@dataclass
class CompanyResearch:
    """Company research summary for interview prep."""
    company_name: str
    industry: str = ""
    products: List[str] = field(default_factory=list)
    recent_news: List[str] = field(default_factory=list)
    culture_notes: List[str] = field(default_factory=list)
    key_people: List[str] = field(default_factory=list)
    tech_stack: List[str] = field(default_factory=list)
    interview_tips: List[str] = field(default_factory=list)


@dataclass
class InterviewPrepKit:
    """Complete interview preparation kit."""
    company: str
    role: str
    questions: List[InterviewQuestion] = field(default_factory=list)
    company_research: Optional[CompanyResearch] = None
    technical_topics: List[str] = field(default_factory=list)
    behavioral_framework: str = "STAR"
    preparation_checklist: List[str] = field(default_factory=list)
    day_of_tips: List[str] = field(default_factory=list)


class InterviewPrepEngine:
    """Generates interview preparation materials."""

    BEHAVIORAL_QUESTIONS = [
        InterviewQuestion(
            question="Tell me about yourself.",
            category=QuestionCategory.BEHAVIORAL,
            answer_framework="Present-Past-Future: Start with current role, "
            "mention relevant past experience, then discuss future goals.",
            key_points=[
                "Keep it under 2 minutes",
                "Focus on professional aspects",
                "Connect to the role you're applying for",
                "Show enthusiasm for the opportunity",
            ],
            difficulty="easy",
        ),
        InterviewQuestion(
            question="What are your strengths?",
            category=QuestionCategory.BEHAVIORAL,
            answer_framework="Strength + Evidence + Relevance: State the strength, "
            "provide a specific example, and explain how it applies to the role.",
            key_points=[
                "Choose strengths relevant to the role",
                "Provide concrete examples",
                "Show self-awareness",
                "Connect to job requirements",
            ],
            difficulty="easy",
        ),
        InterviewQuestion(
            question="Tell me about a time you faced a challenge.",
            category=QuestionCategory.BEHAVIORAL,
            answer_framework="STAR Method: Situation, Task, Action, Result. "
            "Describe the context, your responsibility, what you did, and the outcome.",
            key_points=[
                "Use the STAR framework",
                "Choose a relevant example",
                "Quantify results when possible",
                "Show what you learned",
            ],
            difficulty="medium",
        ),
        InterviewQuestion(
            question="Why do you want to work here?",
            category=QuestionCategory.CULTURE_FIT,
            answer_framework="Company Research + Personal Values + Career Goals: "
            "Show you've researched the company and explain alignment.",
            key_points=[
                "Reference specific company initiatives",
                "Connect to personal values",
                "Show genuine enthusiasm",
                "Mention how you can contribute",
            ],
            difficulty="medium",
        ),
        InterviewQuestion(
            question="Describe a time you worked in a team.",
            category=QuestionCategory.BEHAVIORAL,
            answer_framework="STAR with Team Focus: Highlight collaboration, "
            "communication, and your specific contribution to team success.",
            key_points=[
                "Emphasize collaboration",
                "Show communication skills",
                "Highlight your specific role",
                "Discuss team outcomes",
            ],
            difficulty="medium",
        ),
    ]

    TECHNICAL_QUESTIONS_AI = [
        InterviewQuestion(
            question="Explain the transformer architecture.",
            category=QuestionCategory.TECHNICAL,
            answer_framework="Attention mechanism + Position encoding + "
            "Feed-forward layers. Explain self-attention and why it's powerful.",
            key_points=[
                "Self-attention mechanism",
                "Multi-head attention",
                "Positional encoding",
                "Advantages over RNNs",
            ],
            example_answer=(
                "Transformers use self-attention to process all positions simultaneously. "
                "The key innovation is the attention mechanism that computes weighted "
                "relationships between all tokens. Multi-head attention allows the model "
                "to focus on different aspects. Positional encoding adds sequence order "
                "information since transformers process tokens in parallel."
            ),
            difficulty="hard",
        ),
        InterviewQuestion(
            question="How does RAG work?",
            category=QuestionCategory.TECHNICAL,
            answer_framework="Retrieval + Augmentation + Generation: "
            "Explain how external knowledge is retrieved and used to augment LLM responses.",
            key_points=[
                "Document chunking and embedding",
                "Vector similarity search",
                "Context injection",
                "Prompt engineering",
            ],
            example_answer=(
                "RAG retrieves relevant documents using embedding similarity, "
                "injects them into the prompt context, and uses the LLM to generate "
                "grounded responses. This reduces hallucination and keeps knowledge current."
            ),
            difficulty="medium",
        ),
        InterviewQuestion(
            question="Explain fine-tuning vs prompt engineering.",
            category=QuestionCategory.TECHNICAL,
            answer_framework="Compare approaches: Cost, flexibility, performance, "
            "and use cases for each method.",
            key_points=[
                "Cost comparison",
                "Flexibility trade-offs",
                "Performance characteristics",
                "When to use each approach",
            ],
            difficulty="medium",
        ),
    ]

    TECHNICAL_QUESTIONS_GENERAL = [
        InterviewQuestion(
            question="Explain the difference between SQL and NoSQL databases.",
            category=QuestionCategory.TECHNICAL,
            answer_framework="Schema, scalability, consistency, and use cases.",
            key_points=[
                "Schema rigidity vs flexibility",
                "Vertical vs horizontal scaling",
                "ACID vs eventual consistency",
                "When to use each",
            ],
            difficulty="medium",
        ),
        InterviewQuestion(
            question="How does caching work?",
            category=QuestionCategory.TECHNICAL,
            answer_framework="Cache layers, invalidation strategies, and trade-offs.",
            key_points=[
                "In-memory vs distributed caching",
                "Cache invalidation strategies",
                "TTL and eviction policies",
                "Cache-aside vs write-through",
            ],
            difficulty="medium",
        ),
    ]

    QUESTIONS_FOR_INTERVIEWER = [
        "What does a typical day look like in this role?",
        "What are the biggest challenges the team is currently facing?",
        "How is success measured in this position?",
        "What's the team structure and how does collaboration work?",
        "What are the growth opportunities within the team?",
        "What technologies is the team planning to adopt?",
        "How does the team approach code review and quality?",
        "What's the on-call or work-life balance like?",
    ]

    PREPARATION_CHECKLIST = [
        "Research the company's mission, products, and recent news",
        "Review the job description and match your experience",
        "Prepare 3-5 questions to ask the interviewer",
        "Practice STAR method for behavioral questions",
        "Review technical concepts relevant to the role",
        "Prepare your portfolio/GitHub highlights",
        "Test your setup if it's a video interview",
        "Prepare a concise 'Tell me about yourself' answer",
        "Have examples ready for team collaboration",
        "Research the interviewer(s) on LinkedIn",
    ]

    DAY_OF_TIPS = [
        "Arrive 10-15 minutes early (or join video call 5 min early)",
        "Bring copies of your resume",
        "Have a glass of water nearby",
        "Keep notes handy but don't read from them",
        "Smile and maintain good posture",
        "Take a moment to think before answering",
        "Ask clarifying questions if needed",
        "Send a thank-you email within 24 hours",
    ]

    def __init__(self):
        self._prep_kits: Dict[str, InterviewPrepKit] = {}

    def generate_prep_kit(
        self,
        company: str,
        role: str,
        is_ai_role: bool = True,
        company_research: Optional[CompanyResearch] = None,
    ) -> InterviewPrepKit:
        """Generate a complete interview preparation kit.

        Args:
            company: Company name.
            role: Job role/title.
            is_ai_role: Whether this is an AI/ML role.
            company_research: Optional company research data.

        Returns:
            InterviewPrepKit with all preparation materials.
        """
        questions = list(self.BEHAVIORAL_QUESTIONS)

        if is_ai_role:
            questions.extend(self.TECHNICAL_QUESTIONS_AI)
        else:
            questions.extend(self.TECHNICAL_QUESTIONS_GENERAL)

        questions_for_them = [
            InterviewQuestion(
                question=q,
                category=QuestionCategory.QUESTIONS_FOR_THEM,
                answer_framework="Listen actively and take notes.",
                key_points=["Show genuine interest", "Take notes"],
            )
            for q in self.QUESTIONS_FOR_INTERVIEWER[:5]
        ]
        questions.extend(questions_for_them)

        tech_topics = self._get_tech_topics(is_ai_role)

        kit = InterviewPrepKit(
            company=company,
            role=role,
            questions=questions,
            company_research=company_research,
            technical_topics=tech_topics,
            preparation_checklist=list(self.PREPARATION_CHECKLIST),
            day_of_tips=list(self.DAY_OF_TIPS),
        )

        self._prep_kits[f"{company}_{role}"] = kit
        return kit

    def get_questions_by_category(
        self, kit: InterviewPrepKit, category: QuestionCategory
    ) -> List[InterviewQuestion]:
        """Get questions filtered by category."""
        return [q for q in kit.questions if q.category == category]

    def get_question_count(self, kit: InterviewPrepKit) -> Dict[str, int]:
        """Count questions by category."""
        counts = {}
        for q in kit.questions:
            cat = q.category.value
            counts[cat] = counts.get(cat, 0) + 1
        return counts

    def generate_company_research_template(
        self, company: str
    ) -> CompanyResearch:
        """Generate a template for company research."""
        return CompanyResearch(
            company_name=company,
            industry="",
            products=[],
            recent_news=[],
            culture_notes=[],
            key_people=[],
            tech_stack=[],
            interview_tips=[
                f"Research {company}'s recent earnings calls",
                f"Check {company}'s engineering blog",
                f"Look at {company}'s recent product launches",
                "Review employee experiences on Glassdoor",
                "Check recent news about the company",
            ],
        )

    def get_prep_kit(self, company: str, role: str) -> Optional[InterviewPrepKit]:
        """Retrieve a stored prep kit."""
        return self._prep_kits.get(f"{company}_{role}")

    def _get_tech_topics(self, is_ai_role: bool) -> List[str]:
        """Get relevant technical topics to review."""
        if is_ai_role:
            return [
                "Transformer architecture",
                "Attention mechanisms",
                "RAG (Retrieval Augmented Generation)",
                "Fine-tuning techniques",
                "Vector databases",
                "LLM evaluation metrics",
                "Prompt engineering",
                "AI safety and alignment",
                "MLOps and model deployment",
                "Python async programming",
            ]
        return [
            "System design principles",
            "Database design",
            "API design (REST/GraphQL)",
            "Caching strategies",
            "Authentication/Authorization",
            "Testing methodologies",
            "CI/CD pipelines",
            "Cloud services (AWS/GCP/Azure)",
        ]
