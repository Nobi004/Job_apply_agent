from typing import Dict, List


class JobScorer:
    def __init__(self, user_profile: dict):
        self.skills = [s.lower() for s in user_profile.get("skills", [])]
        self.target_roles = user_profile.get("target_role", "").lower()

    def score(self, job: Dict) -> float:
        score = 0.0
        title = job.get("title", "").lower()
        description = job.get("description", "").lower()
        text = f"{title} {description}"

        # Title match (0-40 points)
        role_keywords = [
            "ai engineer", "ml engineer", "machine learning engineer",
            "data scientist", "gen ai", "generative ai",
            "llm engineer", "nlp engineer", "computer vision",
            "deep learning", "research engineer", "ai/ml",
        ]
        if any(role in title for role in role_keywords):
            score += 40
        elif any(role in text for role in role_keywords):
            score += 20

        # Broad technology match (0-30 points)
        broad_keywords = [
            "python", "machine learning", "deep learning", "ai",
            "artificial intelligence", "neural network", "nlp",
            "computer vision", "data science", "mlops",
            "tensorflow", "pytorch", "langchain", "llm",
            "openai", "azure", "aws", "docker", "kubernetes",
        ]
        broad_matches = sum(1 for kw in broad_keywords if kw in text)
        score += min(30, broad_matches * 3)

        # Specific skill match (0-20 points)
        if self.skills:
            matched = sum(1 for s in self.skills if s in text)
            score += min(20, (matched / max(len(self.skills), 1)) * 20)

        # Remote bonus (0-10 points)
        if job.get("remote", False):
            score += 10

        return round(min(100, score), 1)
