"""Salary Negotiation AI.

Generates negotiation strategies, counter-offer scripts, and timing
advice based on market data and candidate profile.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class NegotiationPoint:
    topic: str
    candidate_position: str
    market_evidence: str
    script: str
    priority: str  # high, medium, low


@dataclass
class NegotiationPlan:
    overall_strategy: str = ""
    opening_script: str = ""
    points: List[NegotiationPoint] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    timing_advice: str = ""
    counter_offer_amount: Optional[int] = None
    walk_away_point: Optional[int] = None
    source: str = "fallback"

    def to_dict(self) -> dict:
        return {
            "overall_strategy": self.overall_strategy,
            "opening_script": self.opening_script,
            "points": [
                {
                    "topic": p.topic,
                    "candidate_position": p.candidate_position,
                    "market_evidence": p.market_evidence,
                    "script": p.script,
                    "priority": p.priority,
                }
                for p in self.points
            ],
            "risks": self.risks,
            "timing_advice": self.timing_advice,
            "counter_offer_amount": self.counter_offer_amount,
            "walk_away_point": self.walk_away_point,
            "source": self.source,
        }


class SalaryNegotiator:
    """Generate salary negotiation strategies."""

    def __init__(self, llm_client=None):
        self._llm = llm_client

    def negotiate(
        self,
        offer: Dict[str, Any],
        market_data: Optional[Dict] = None,
        candidate_profile: Optional[Dict] = None,
    ) -> NegotiationPlan:
        """Generate a negotiation plan for a job offer.

        Args:
            offer: Job offer details {salary, equity, bonus, benefits, location, role}.
            market_data: Market intelligence data from MarketIntelligence.
            candidate_profile: Candidate info {skills, experience_years, current_salary}.

        Returns:
            NegotiationPlan with scripts, points, and strategy.
        """
        if self._llm:
            try:
                return self._negotiate_llm(offer, market_data, candidate_profile)
            except Exception as e:
                logger.warning("LLM negotiation failed: %s", e)

        return self._negotiate_rule_based(offer, market_data, candidate_profile)

    def _negotiate_llm(
        self,
        offer: Dict,
        market_data: Optional[Dict],
        profile: Optional[Dict],
    ) -> NegotiationPlan:
        import json

        prompt = (
            "Generate a salary negotiation plan for this job offer.\n\n"
            f"Offer: {json.dumps(offer)}\n"
            f"Market Data: {json.dumps(market_data or {})}\n"
            f"Candidate Profile: {json.dumps(profile or {})}\n\n"
            "Return JSON with:\n"
            "- overall_strategy: 2-3 sentence strategy\n"
            "- opening_script: exact words to say\n"
            "- points: [{topic, candidate_position, market_evidence, script, priority}]\n"
            "- risks: [str]\n"
            "- timing_advice: when to negotiate\n"
            "- counter_offer_amount: suggested counter (number)\n"
            "- walk_away_point: minimum acceptable (number)"
        )
        response = self._llm.generate(prompt, temperature=0.5, max_tokens=2000)
        data = json.loads(response)

        plan = NegotiationPlan(
            overall_strategy=data.get("overall_strategy", ""),
            opening_script=data.get("opening_script", ""),
            risks=data.get("risks", []),
            timing_advice=data.get("timing_advice", ""),
            counter_offer_amount=data.get("counter_offer_amount"),
            walk_away_point=data.get("walk_away_point"),
            source="ai",
        )
        for p in data.get("points", []):
            plan.points.append(NegotiationPoint(**p))
        return plan

    def _negotiate_rule_based(
        self,
        offer: Dict,
        market_data: Optional[Dict],
        profile: Optional[Dict],
    ) -> NegotiationPlan:
        offered_salary = offer.get("salary") or offer.get("salary_min") or 0
        role = offer.get("role", offer.get("title", ""))
        _location = offer.get("location", "")

        # Extract market salary if available
        market_median = 0
        if market_data and "salary_distribution" in market_data:
            for sd in market_data["salary_distribution"]:
                if sd.get("role", "").lower() in role.lower():
                    market_median = sd.get("median", 0)
                    break

        # Calculate counter-offer
        counter_offer = None
        walk_away = None
        if offered_salary > 0:
            counter_offer = round(offered_salary * 1.15)  # 15% increase
            walk_away = round(offered_salary * 0.9)  # 10% below offer as walk-away

        # Build negotiation points
        points = []

        # Base salary
        if offered_salary > 0:
            if market_median > offered_salary:
                points.append(
                    NegotiationPoint(
                        topic="Base Salary",
                        candidate_position=f"Based on market data, the median for {role} is ${market_median:,}",
                        market_evidence=f"Market median: ${market_median:,} for {role} roles",
                        script=(
                            f"Thank you for the offer. Based on my research, the market rate for "
                            f"{role} roles is around ${market_median:,}. Given my experience and "
                            f"skills, I'd like to discuss a base salary closer to ${counter_offer:,}."
                        ),
                        priority="high",
                    )
                )
            else:
                points.append(
                    NegotiationPoint(
                        topic="Base Salary",
                        candidate_position="Looking for competitive compensation",
                        market_evidence="Offer is within market range",
                        script=(
                            f"I'm excited about this opportunity. I'd like to discuss the base "
                            f"salary — would there be room to move to ${counter_offer:,}?"
                        ),
                        priority="high",
                    )
                )

        # Experience leverage
        years = (profile or {}).get("experience_years", 0)
        if years >= 5:
            points.append(
                NegotiationPoint(
                    topic="Experience Premium",
                    candidate_position=f"With {years}+ years of experience, I bring significant value",
                    market_evidence="Senior candidates typically command 10-20% premium",
                    script=(
                        f"With {years} years of hands-on experience, including production systems "
                        f"at scale, I believe a senior-level compensation would be appropriate."
                    ),
                    priority="medium",
                )
            )

        # Remote work
        if not offer.get("remote", False):
            points.append(
                NegotiationPoint(
                    topic="Remote Work Flexibility",
                    candidate_position="Preferring hybrid/remote arrangement",
                    market_evidence="Remote roles are increasingly standard in tech",
                    script=(
                        "I'd also like to discuss remote work flexibility. "
                        "I'm most productive in a hybrid or remote arrangement."
                    ),
                    priority="medium",
                )
            )

        # Signing bonus / equity
        if not offer.get("equity") and not offer.get("signing_bonus"):
            points.append(
                NegotiationPoint(
                    topic="Signing Bonus or Equity",
                    candidate_position="Open to alternative compensation forms",
                    market_evidence="Equity and signing bonuses are common in tech offers",
                    script=(
                        "If there's limited flexibility on base salary, "
                        "would there be room for a signing bonus or equity component?"
                    ),
                    priority="low",
                )
            )

        # Build strategy
        if counter_offer:
            strategy = (
                f"Negotiate the ${offered_salary:,} offer upward by targeting ${counter_offer:,} "
                f"using market data and experience as leverage. Focus on base salary first, "
                f"then explore signing bonus or equity if needed."
            )
        else:
            strategy = (
                "Negotiate the overall compensation package — focus on signing bonus, "
                "equity, and benefits since no base salary was provided."
            )

        opening = (
            f"Thank you so much for extending this offer — I'm genuinely excited about "
            f"joining {offer.get('company', 'the team')}. I've reviewed the package and "
            f"would love to discuss a few aspects before finalizing."
        )

        timing = (
            "Respond within 2-3 business days of receiving the offer. "
            "Express enthusiasm first, then negotiate. "
            "Never give a counter-offer number on the phone — ask for time to review."
        )

        risks = [
            "Pushing too hard may jeopardize the offer",
            "Some companies have fixed salary bands with no flexibility",
            "Negotiating non-salary benefits is often easier than base salary",
        ]

        return NegotiationPlan(
            overall_strategy=strategy,
            opening_script=opening,
            points=points,
            risks=risks,
            timing_advice=timing,
            counter_offer_amount=counter_offer,
            walk_away_point=walk_away,
            source="fallback",
        )
