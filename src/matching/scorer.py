from typing import Dict


class JobScorer:
    def __init__(self, user_profile: dict):
        self.skills = [s.lower() for s in user_profile.get("skills", [])]
        self.target_roles = user_profile.get("target_role", "").lower()

    def score(self, job: Dict) -> float:
        score = 0.0
        text = f"{job.get('title', '')} {job.get('description', '')}".lower()

        title = job.get("title", "").lower()
        role_keywords = [
            "ai engineer",
            "ml engineer",
            "machine learning",
            "data scientist",
            "gen ai",
            "generative ai",
            "llm engineer",
            "nlp engineer",
            "computer vision",
            "deep learning",
            "research engineer",
        ]
        if any(role in title for role in role_keywords):
            score += 30

        if self.skills:
            matched = sum(1 for s in self.skills if s in text)
            score += min(50, (matched / len(self.skills)) * 50)

        if job.get("remote", False):
            score += 10

        description = job.get("description", "").lower()
        startup_keywords = [
            "startup",
            "series a",
            "series b",
            "seed",
            "early stage",
            "funded",
            "venture",
        ]
        if any(w in description for w in startup_keywords):
            score += 10

        return round(min(100, score), 1)
