"""Writing style analyzer for outreach message generation.

Analyzes the user's past messages to learn their style, tone, and patterns
for generating new outreach that sounds natural and authentic.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import List


@dataclass
class StyleProfile:
    """Analyzed writing style profile."""

    avg_sentence_length: float = 0.0
    common_openers: List[str] = field(default_factory=list)
    common_closers: List[str] = field(default_factory=list)
    tone: str = "professional"  # professional, casual, warm, formal
    formality_score: float = 0.5  # 0=very casual, 1=very formal
    uses_emoji: bool = False
    avg_message_length: float = 0.0
    vocabulary_complexity: float = 0.5  # 0=simple, 1=complex
    question_frequency: float = 0.0  # % of messages with questions
    personalization_markers: List[str] = field(default_factory=list)


class WritingStyleAnalyzer:
    """Analyzes writing style from sample messages."""

    CASUAL_MARKERS = {
        "hey",
        "hi",
        "hello",
        "thanks",
        "thank",
        "cheers",
        "best",
        "regards",
        "sincerely",
        "talk soon",
        "looking forward",
        "excited",
    }

    FORMAL_MARKERS = {
        "dear",
        "sir",
        "madam",
        "respectfully",
        "pursuant",
        "hereby",
        "regarding",
        "furthermore",
        "sincerely",
        "respectfully",
    }

    TONE_KEYWORDS = {
        "warm": ["excited", "love", "passionate", "thrilled", "happy", "great"],
        "professional": ["experience", "qualifications", "background", "expertise", "skills"],
        "casual": ["hey", "cool", "awesome", "btw", "fyi", "ngl"],
    }

    def __init__(self):
        self._compiled_patterns = {}

    def analyze(self, messages: List[str]) -> StyleProfile:
        """Analyze a list of messages to build a style profile.

        Args:
            messages: List of message texts to analyze.

        Returns:
            StyleProfile with detected style characteristics.
        """
        if not messages:
            return StyleProfile()

        sentences = []
        word_counts = []
        question_count = 0

        for msg in messages:
            sents = self._split_sentences(msg)
            sentences.extend(sents)
            word_counts.append(len(msg.split()))
            if "?" in msg:
                question_count += 1

        avg_sentence_length = sum(len(s.split()) for s in sentences) / len(sentences) if sentences else 0

        common_openers = self._extract_openers(messages)
        common_closers = self._extract_closers(messages)
        tone = self._detect_tone(messages)
        formality = self._calculate_formality(messages)
        uses_emoji = any(self._contains_emoji(m) for m in messages)
        vocabulary_complexity = self._assess_vocabulary(sentences)
        question_frequency = question_count / len(messages) if messages else 0
        personalization = self._find_personalization(messages)

        return StyleProfile(
            avg_sentence_length=avg_sentence_length,
            common_openers=common_openers,
            common_closers=common_closers,
            tone=tone,
            formality_score=formality,
            uses_emoji=uses_emoji,
            avg_message_length=sum(word_counts) / len(word_counts) if word_counts else 0,
            vocabulary_complexity=vocabulary_complexity,
            question_frequency=question_frequency,
            personalization_markers=personalization,
        )

    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        return [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]

    def _extract_openers(self, messages: List[str], top_n: int = 5) -> List[str]:
        """Extract common message openers."""
        openers = []
        for msg in messages:
            first_line = msg.split("\n")[0].strip()
            if first_line:
                words = first_line.split()[:3]
                openers.append(" ".join(words))

        counts = Counter(openers)
        return [opener for opener, _ in counts.most_common(top_n)]

    def _extract_closers(self, messages: List[str], top_n: int = 5) -> List[str]:
        """Extract common message closers."""
        closers = []
        for msg in messages:
            lines = [l.strip() for l in msg.strip().split("\n") if l.strip()]
            if lines:
                last_line = lines[-1]
                closers.append(last_line)

        counts = Counter(closers)
        return [closer for closer, _ in counts.most_common(top_n)]

    def _detect_tone(self, messages: List[str]) -> str:
        """Detect overall tone of messages."""
        text = " ".join(messages).lower()

        scores = {}
        for tone, keywords in self.TONE_KEYWORDS.items():
            scores[tone] = sum(1 for kw in keywords if kw in text)

        if not scores or max(scores.values()) == 0:
            return "professional"
        return max(scores, key=scores.get)  # type: ignore[arg-type]

    def _calculate_formality(self, messages: List[str]) -> float:
        """Calculate formality score (0=casual, 1=formal)."""
        text = " ".join(messages).lower()

        formal_count = sum(1 for word in self.FORMAL_MARKERS if word in text)
        casual_count = sum(1 for word in self.CASUAL_MARKERS if word in text)

        total = formal_count + casual_count
        if total == 0:
            return 0.5
        return formal_count / total

    def _contains_emoji(self, text: str) -> bool:
        """Check if text contains emoji."""
        emoji_pattern = re.compile(
            "[\U0001f600-\U0001f64f\U0001f300-\U0001f5ff\U0001f680-\U0001f6ff\U0001f1e0-\U0001f1ff]+",
            flags=re.UNICODE,
        )
        return bool(emoji_pattern.search(text))

    def _assess_vocabulary(self, sentences: List[str]) -> float:
        """Assess vocabulary complexity (0=simple, 1=complex)."""
        if not sentences:
            return 0.5

        words = " ".join(sentences).split()
        if not words:
            return 0.5

        avg_word_length = sum(len(w) for w in words) / len(words)
        long_words = sum(1 for w in words if len(w) > 8) / len(words)

        complexity = (avg_word_length / 10 * 0.5) + (long_words * 0.5)
        return min(max(complexity, 0.0), 1.0)

    def _find_personalization(self, messages: List[str]) -> List[str]:
        """Find personalization patterns used in messages."""
        patterns = []

        personal_patterns = [
            (r"(?:your|you've)\s+\w+", "personal_reference"),
            (r"(?:company|team|product|project)\s+\w+", "company_reference"),
            (r"(?:congratulations|congrats)\b", "congratulatory"),
            (r"(?:enjoyed|loved|impressed)\s+(?:reading|learning|seeing)", "complimentary"),
        ]

        text = " ".join(messages).lower()
        for pattern, label in personal_patterns:
            if re.search(pattern, text):
                patterns.append(label)

        return patterns
