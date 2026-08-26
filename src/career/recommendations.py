"""Job Recommendation Engine — prioritizes jobs by expected interview probability.

Combines career graph, interview probability, and outcome learning
to recommend which jobs to apply to first.
"""
import logging
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from ..models.application import Application, ApplicationStatus
from ..models.job import Job
from .interview_probability import InterviewProbabilityPredictor
from .graph import CareerGraph, build_default_graph

logger = logging.getLogger(__name__)


class JobRecommendationEngine:
    """Recommends jobs based on expected interview probability."""

    def __init__(self, session: Session):
        self.session = session
        self.predictor = InterviewProbabilityPredictor(session)
        self.graph = build_default_graph()

    def rank_jobs(
        self,
        jobs: List[Dict],
        top_n: int = 10,
    ) -> List[Dict]:
        """
        Rank jobs by expected interview probability.

        Args:
            jobs: List of job dicts with title, company, description, etc.
            top_n: Number of top jobs to return.

        Returns:
            Ranked list with probability scores.
        """
        scored = []

        for job in jobs:
            # Get fit score if available
            fit_score = job.get("total_score", job.get("fit_score", 50))

            # Predict interview probability
            prediction = self.predictor.predict(
                fit_score=fit_score,
                source=job.get("source", ""),
                company=job.get("company", job.get("company_name", "")),
            )

            # Check career graph relevance
            graph_score = self._graph_relevance(job)

            # Combined score
            combined = (
                prediction["probability"] * 0.6
                + graph_score * 0.2
                + (fit_score / 100) * 0.2
            )

            scored.append({
                **job,
                "interview_probability": prediction["probability_pct"],
                "graph_relevance": round(graph_score * 100, 1),
                "recommendation_score": round(combined * 100, 1),
                "recommendation": prediction["recommendation"],
            })

        # Sort by combined score
        scored.sort(key=lambda x: x["recommendation_score"], reverse=True)

        return scored[:top_n]

    def _graph_relevance(self, job: Dict) -> float:
        """Calculate how relevant a job is to the career graph."""
        title = job.get("title", "").lower()
        description = job.get("description", "").lower()
        combined = f"{title} {description}"

        # Check if job matches any graph nodes
        relevance = 0.0
        for node_id, node in self.graph.nodes.items():
            if node.node_type == "role" and node.label.lower() in combined:
                relevance = max(relevance, 0.8)
            elif node.node_type == "skill" and node.label.lower() in combined:
                relevance = max(relevance, 0.5)

        return relevance

    def get_apply_order(
        self,
        jobs: List[Dict],
        max_per_day: int = 10,
    ) -> List[Dict]:
        """
        Get optimized apply order — highest probability first,
        limited to max_per_day.
        """
        ranked = self.rank_jobs(jobs, top_n=max_per_day)

        # Add timing recommendation
        timing = self.predictor.get_best_timing()
        for i, job in enumerate(ranked):
            job["suggested_priority"] = i + 1

        return ranked
