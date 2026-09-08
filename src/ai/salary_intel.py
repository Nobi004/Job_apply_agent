"""Salary Intelligence Module.

Provides salary range estimation based on role, location, and experience.
Uses LLM with fallback to statistical estimation.
"""

import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class SalaryEstimate:
    role: str
    location: str
    experience_level: str
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    median: Optional[int] = None
    currency: str = "USD"
    confidence: float = 0.0
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "location": self.location,
            "experience_level": self.experience_level,
            "salary_min": self.salary_min,
            "salary_max": self.salary_max,
            "median": self.median,
            "currency": self.currency,
            "confidence": self.confidence,
            "source": self.source,
        }


# Base salary ranges by role and experience (USD annual)
_SALARY_TABLE = {
    "software_engineer": {
        "junior": (60000, 90000),
        "mid": (90000, 130000),
        "senior": (120000, 180000),
        "lead": (150000, 220000),
        "executive": (180000, 300000),
    },
    "data_scientist": {
        "junior": (65000, 95000),
        "mid": (95000, 140000),
        "senior": (130000, 190000),
        "lead": (160000, 230000),
        "executive": (190000, 320000),
    },
    "devops_engineer": {
        "junior": (65000, 95000),
        "mid": (95000, 135000),
        "senior": (125000, 175000),
        "lead": (150000, 210000),
        "executive": (180000, 280000),
    },
    "product_manager": {
        "junior": (70000, 100000),
        "mid": (100000, 150000),
        "senior": (140000, 200000),
        "lead": (170000, 250000),
        "executive": (200000, 350000),
    },
    "ml_engineer": {
        "junior": (75000, 110000),
        "mid": (110000, 160000),
        "senior": (150000, 220000),
        "lead": (180000, 280000),
        "executive": (220000, 400000),
    },
    "default": {
        "junior": (50000, 80000),
        "mid": (80000, 120000),
        "senior": (110000, 160000),
        "lead": (140000, 200000),
        "executive": (170000, 280000),
    },
}

# Location multipliers
_LOCATION_MULTIPLIER = {
    "san francisco": 1.4,
    "new york": 1.35,
    "seattle": 1.3,
    "boston": 1.2,
    "los angeles": 1.15,
    "chicago": 1.05,
    "austin": 1.1,
    "denver": 1.1,
    "dc": 1.2,
    "washington": 1.2,
    "london": 1.1,
    "bangalore": 0.3,
    "hyderabad": 0.3,
    "toronto": 1.0,
    "berlin": 0.9,
    "singapore": 1.05,
    "remote": 1.0,
    "remote (us)": 1.0,
}


class SalaryIntelligence:
    """Estimate salary ranges for roles."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def estimate(self, role: str, location: str = "", experience_level: str = "mid") -> SalaryEstimate:
        if self._llm:
            try:
                return self._estimate_llm(role, location, experience_level)
            except Exception as e:
                logger.warning("LLM salary estimation failed: %s", e)
        return self._estimate_statistical(role, location, experience_level)

    def _estimate_llm(self, role: str, location: str, level: str) -> SalaryEstimate:
        prompt = (
            f"Estimate the salary range for a {level} {role} in {location or 'US'}. "
            'Return JSON: {"salary_min": int, "salary_max": int, "median": int, '
            '"currency": str, "confidence": float 0-1}'
        )
        import json

        response = self._llm.generate(prompt, temperature=0.1)
        data = json.loads(response)
        sal_min = data.get("salary_min")
        sal_max = data.get("salary_max")
        median = data.get("median")
        if not median and sal_min and sal_max:
            median = (sal_min + sal_max) // 2
        return SalaryEstimate(
            role=role,
            location=location,
            experience_level=level,
            salary_min=sal_min,
            salary_max=sal_max,
            median=median,
            currency=data.get("currency", "USD"),
            confidence=data.get("confidence", 0.7),
            source="ai",
        )

    def _estimate_statistical(self, role: str, location: str, level: str) -> SalaryEstimate:
        role_key = self._match_role(role)
        level_key = level.lower().strip()
        if level_key not in _SALARY_TABLE.get(role_key, {}):
            level_key = "mid"

        base = _SALARY_TABLE.get(role_key, _SALARY_TABLE["default"])
        sal_min, sal_max = base.get(level_key, base["mid"])

        multiplier = 1.0
        loc_lower = location.lower()
        for loc_key, mult in _LOCATION_MULTIPLIER.items():
            if loc_key in loc_lower:
                multiplier = mult
                break

        sal_min = int(sal_min * multiplier)
        sal_max = int(sal_max * multiplier)
        median = (sal_min + sal_max) // 2

        return SalaryEstimate(
            role=role,
            location=location,
            experience_level=level,
            salary_min=sal_min,
            salary_max=sal_max,
            median=median,
            confidence=0.6,
            source="fallback",
        )

    def _match_role(self, role: str) -> str:
        role_lower = role.lower()
        if any(kw in role_lower for kw in ["ml", "machine learning", "ai "]):
            return "ml_engineer"
        if any(kw in role_lower for kw in ["data scien", "data analy"]):
            return "data_scientist"
        if any(kw in role_lower for kw in ["devops", "sre", "platform"]):
            return "devops_engineer"
        if any(kw in role_lower for kw in ["product"]):
            return "product_manager"
        return "software_engineer"

    def compare_offers(self, offers: list) -> list:
        """Compare multiple salary offers sorted by median descending."""
        estimates = []
        for o in offers:
            if isinstance(o, dict):
                estimates.append(SalaryEstimate(**o))
            else:
                estimates.append(o)
        return sorted(estimates, key=lambda e: e.median or 0, reverse=True)
