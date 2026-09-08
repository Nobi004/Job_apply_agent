"""Writing Style Profile — learns user's writing patterns for personalization.

Analyzes previous writing samples to capture tone, vocabulary, formality,
and other stylistic elements for generating personalized cover letters.
"""

import re
from dataclasses import dataclass, field
from typing import Any, List


@dataclass
class StyleProfile:
    """Captured writing style characteristics."""

    avg_sentence_length: float = 0.0
    avg_word_length: float = 0.0
    formality_score: float = 0.5  # 0=casual, 1=formal
    technical_density: float = 0.0  # Ratio of technical terms
    first_person_ratio: float = 0.0
    uses_humor: bool = False
    confidence_level: float = 0.5  # 0=modest, 1=confident
    vocabulary_richness: float = 0.0  # Type-token ratio
    preferred_greeting: str = "Dear Hiring Manager,"
    preferred_closing: str = "Best regards,"
    common_phrases: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "avg_sentence_length": round(self.avg_sentence_length, 1),
            "avg_word_length": round(self.avg_word_length, 1),
            "formality_score": round(self.formality_score, 2),
            "technical_density": round(self.technical_density, 2),
            "first_person_ratio": round(self.first_person_ratio, 2),
            "uses_humor": self.uses_humor,
            "confidence_level": round(self.confidence_level, 2),
            "vocabulary_richness": round(self.vocabulary_richness, 2),
            "preferred_greeting": self.preferred_greeting,
            "preferred_closing": self.preferred_closing,
            "common_phrases": self.common_phrases[:5],
        }


class WritingStyleAnalyzer:
    """Analyzes writing samples to build a style profile."""

    FORMAL_INDICATORS = [
        "therefore",
        "furthermore",
        "moreover",
        "consequently",
        "regarding",
        "concerning",
        "subsequently",
        "accordingly",
        "whereas",
        "hence",
        "thus",
    ]

    CASUAL_INDICATORS = [
        "really",
        "just",
        "pretty",
        "kind of",
        "sort of",
        "actually",
        "basically",
        "honestly",
        "awesome",
        "great",
    ]

    CONFIDENCE_WORDS = [
        "achieved",
        "led",
        "designed",
        "built",
        "delivered",
        "improved",
        "increased",
        "reduced",
        "launched",
        "created",
        "managed",
        "directed",
        "established",
        "pioneered",
    ]

    HUMOR_INDICATORS = [
        "fun fact",
        "plot twist",
        "spoiler",
        "btw",
        "fyi",
        "long story short",
        "needless to say",
    ]

    TECHNICAL_PATTERNS = [
        r"\b(python|java|javascript|typescript|go|rust|c\+\+)\b",
        r"\b(react|vue|angular|django|fastapi|flask|spring)\b",
        r"\b(aws|gcp|azure|docker|kubernetes|terraform)\b",
        r"\b(api|sdk|cli|http|rest|graphql|grpc)\b",
        r"\b(sql|nosql|redis|postgres|mongo|elastic)\b",
    ]

    def analyze(self, text_samples: List[str]) -> StyleProfile:
        """
        Analyze writing samples and return a style profile.

        Args:
            text_samples: List of text strings (emails, cover letters, etc.)
        """
        if not text_samples:
            return StyleProfile()

        combined = "\n\n".join(text_samples)
        sentences = self._split_sentences(combined)
        words = self._split_words(combined)

        profile = StyleProfile()
        profile.avg_sentence_length = self._avg_sentence_length(sentences)
        profile.avg_word_length = self._avg_word_length(words)
        profile.formality_score = self._score_formality(combined)
        profile.technical_density = self._score_technical_density(words)
        profile.first_person_ratio = self._score_first_person(words)
        profile.uses_humor = self._detect_humor(combined)
        profile.confidence_level = self._score_confidence(combined)
        profile.vocabulary_richness = self._vocabulary_richness(words)
        profile.preferred_greeting = self._extract_greeting(combined)
        profile.preferred_closing = self._extract_closing(combined)
        profile.common_phrases = self._extract_common_phrases(combined)

        return profile

    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        return [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]

    def _split_words(self, text: str) -> List[str]:
        """Split text into words."""
        return re.findall(r"\b[a-zA-Z]+\b", text.lower())

    def _avg_sentence_length(self, sentences: List[str]) -> float:
        """Calculate average sentence length in words."""
        if not sentences:
            return 0
        lengths = [len(s.split()) for s in sentences]
        return sum(lengths) / len(lengths)

    def _avg_word_length(self, words: List[str]) -> float:
        """Calculate average word length."""
        if not words:
            return 0
        return sum(len(w) for w in words) / len(words)

    def _score_formality(self, text: str) -> float:
        """Score formality from 0 (casual) to 1 (formal)."""
        text_lower = text.lower()
        formal_count = sum(1 for w in self.FORMAL_INDICATORS if w in text_lower)
        casual_count = sum(1 for w in self.CASUAL_INDICATORS if w in text_lower)
        total = formal_count + casual_count
        if total == 0:
            return 0.5
        return formal_count / total

    def _score_technical_density(self, words: List[str]) -> float:
        """Calculate ratio of technical terms."""
        if not words:
            return 0
        text = " ".join(words)
        technical_count = sum(1 for pattern in self.TECHNICAL_PATTERNS if re.findall(pattern, text))
        return min(1.0, technical_count / max(len(words) / 100, 1))

    def _score_first_person(self, words: List[str]) -> float:
        """Calculate first-person pronoun usage ratio."""
        if not words:
            return 0
        first_person = {"i", "me", "my", "mine", "myself"}
        count = sum(1 for w in words if w in first_person)
        return count / len(words)

    def _detect_humor(self, text: str) -> bool:
        """Detect humor indicators."""
        text_lower = text.lower()
        return any(phrase in text_lower for phrase in self.HUMOR_INDICATORS)

    def _score_confidence(self, text: str) -> float:
        """Score confidence level from word choice."""
        text_lower = text.lower()
        confidence_count = sum(1 for w in self.CONFIDENCE_WORDS if w in text_lower)
        sentences = self._split_sentences(text)
        if not sentences:
            return 0.5
        return min(1.0, confidence_count / max(len(sentences) / 5, 1))

    def _vocabulary_richness(self, words: List[str]) -> float:
        """Calculate type-token ratio (vocabulary richness)."""
        if not words:
            return 0
        unique = set(words)
        return len(unique) / len(words)

    def _extract_greeting(self, text: str) -> str:
        """Extract preferred greeting pattern."""
        patterns = [
            r"(Dear\s+\w[\w\s]*,)",
            r"(Hi\s+\w[\w\s]*,)",
            r"(Hello\s+\w[\w\s]*,)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        return "Dear Hiring Manager,"

    def _extract_closing(self, text: str) -> str:
        """Extract preferred closing pattern."""
        patterns = [
            r"(Best regards,?\s*\n[\w\s.]+)",
            r"(Sincerely,?\s*\n[\w\s.]+)",
            r"(Thank you,?\s*\n[\w\s.]+)",
            r"(Kind regards,?\s*\n[\w\s.]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return "Best regards,"

    def _extract_common_phrases(self, text: str) -> List[str]:
        """Extract frequently used phrases."""
        # Simple bigram extraction
        words = self._split_words(text)
        if len(words) < 2:
            return []

        bigrams = [f"{words[i]} {words[i + 1]}" for i in range(len(words) - 1)]

        # Count and return most common
        phrase_counts: dict[str, Any] = {}
        for bigram in bigrams:
            phrase_counts[bigram] = phrase_counts.get(bigram, 0) + 1

        sorted_phrases = sorted(phrase_counts.items(), key=lambda x: x[1], reverse=True)
        return [phrase for phrase, count in sorted_phrases[:10] if count > 1]
