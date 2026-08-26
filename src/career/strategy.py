"""Career Strategy Agent — synthesizes analytics, graph, and outcomes into strategic advice.

Provides high-level career intelligence like:
- "Your LLM application conversion rate is 3x higher than ML roles"
- "Companies in fintech respond 40% faster"
- "Tuesday 10am applications have 2x interview rate"
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, List

from sqlalchemy.orm import Session

from .analytics import CareerAnalytics
from .interview_probability import InterviewProbabilityPredictor
from .learning import OutcomeLearner
from .recommendations import JobRecommendationEngine

logger = logging.getLogger(__name__)


class CareerStrategyAgent:
    """High-level career strategy advisor."""

    def __init__(self, session: Session):
        self.session = session
        self.analytics = CareerAnalytics(session)
        self.predictor = InterviewProbabilityPredictor(session)
        self.learner = OutcomeLearner(session)
        self.recommender = JobRecommendationEngine(session)

    def get_strategy(self, days: int = 90) -> Dict:
        """
        Generate a comprehensive career strategy report.

        Returns insights, recommendations, and action items.
        """
        overview = self.analytics.get_overview(days=days)
        by_source = self.analytics.get_by_source(days=days)
        by_company = self.analytics.get_by_company_size(days=days)
        trends = self.analytics.get_time_trends(days=days)
        quality_corr = self.analytics.get_application_quality_correlation(days=days)
        weights = self.learner.get_feature_weights(days=days)
        suggestions = self.learner.get_improvement_suggestions()
        timing = self.predictor.get_best_timing()

        insights = []
        insights.extend(self._source_insights(by_source))
        insights.extend(self._timing_insights(timing))
        insights.extend(self._quality_insights(quality_corr))
        insights.extend(self._trend_insights(trends))

        return {
            "period_days": days,
            "overview": overview,
            "insights": insights,
            "source_breakdown": by_source,
            "company_breakdown": by_company,
            "trends": trends,
            "quality_correlation": quality_corr,
            "feature_weights": weights,
            "improvement_suggestions": suggestions,
            "timing_recommendation": timing,
            "action_items": self._generate_action_items(
                overview, insights, suggestions
            ),
        }

    def _source_insights(self, by_source: List[Dict]) -> List[str]:
        """Generate insights from source breakdown."""
        insights = []
        if not by_source:
            return insights

        best = max(by_source, key=lambda x: x["interview_rate"])
        worst = min(by_source, key=lambda x: x["interview_rate"])

        if best["interview_rate"] > worst["interview_rate"] * 2 and best["total"] >= 3:
            insights.append(
                f"Best source: {best['source']} — "
                f"{best['interview_rate']:.0f}% interview rate "
                f"({best['total']} applications)"
            )

        if worst["interview_rate"] < 0.05 and worst["total"] >= 5:
            insights.append(
                f"Consider dropping {worst['source']} — "
                f"only {worst['interview_rate']:.0f}% interview rate "
                f"after {worst['total']} applications"
            )

        return insights

    def _timing_insights(self, timing: Dict) -> List[str]:
        """Generate insights from timing recommendations."""
        return [
            f"Best days to apply: {', '.join(timing['best_days'])}",
            f"Best hours: {', '.join(str(h) for h in timing['best_hours'])}",
        ]

    def _quality_insights(self, quality_corr: Dict) -> List[str]:
        """Generate insights from quality correlation."""
        insights = []
        if quality_corr.get("total_scored", 0) < 5:
            return insights

        advantage = quality_corr.get("score_advantage", 0)
        if advantage > 10:
            insights.append(
                f"Higher quality scores correlate with interviews "
                f"(+{advantage:.0f} avg score advantage)"
            )
        elif advantage < -5:
            insights.append(
                "Quality scores don't yet correlate with outcomes — "
                "the scoring model may need calibration"
            )

        return insights

    def _trend_insights(self, trends: List[Dict]) -> List[str]:
        """Generate insights from weekly trends."""
        if len(trends) < 2:
            return []

        insights = []
        recent = trends[-1]
        previous = trends[-2]

        if recent["applied"] > previous["applied"] * 1.5:
            insights.append(
                f"Application volume increasing: "
                f"{recent['applied']} this week vs {previous['applied']} last week"
            )
        elif recent["applied"] < previous["applied"] * 0.5:
            insights.append(
                f"Application volume decreasing: "
                f"{recent['applied']} this week vs {previous['applied']} last week"
            )

        return insights

    def _generate_action_items(
        self,
        overview: Dict,
        insights: List[str],
        suggestions: List[str],
    ) -> List[str]:
        """Generate concrete action items."""
        actions = []

        if overview["response_rate"] < 10:
            actions.append("Improve application quality — response rate is below 10%")

        if overview["total_applications"] < 10:
            actions.append("Apply to more jobs — need more data for reliable predictions")

        if overview["interview_rate"] > 30:
            actions.append("Strong interview rate — consider negotiating offers more aggressively")

        actions.extend(suggestions[:3])

        return actions

    def get_quick_summary(self) -> str:
        """Get a one-paragraph career strategy summary."""
        overview = self.analytics.get_overview(days=30)
        suggestions = self.learner.get_improvement_suggestions()

        summary = (
            f"Last 30 days: {overview['total_applications']} applications, "
            f"{overview['interviews']} interviews "
            f"({overview['interview_rate']:.0f}% rate), "
            f"{overview['offers']} offers."
        )

        if suggestions:
            summary += f" Key insight: {suggestions[0]}"

        return summary
