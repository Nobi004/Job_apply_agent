"""Career intelligence routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ...career.analytics import CareerAnalytics
from ...career.graph import CareerGraph
from ...career.interview_probability import InterviewProbabilityPredictor
from ...career.recommendations import JobRecommendationEngine
from ...career.strategy import CareerStrategyAgent
from ..deps import get_current_user_id, get_db

router = APIRouter(prefix="/career", tags=["career"])


@router.get("/analytics")
def get_analytics(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get career analytics for current user."""
    analytics = CareerAnalytics(db, user_id=user_id)
    return analytics.get_overview()


@router.get("/strategy")
def get_strategy(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get career strategy recommendations for current user."""
    agent = CareerStrategyAgent(db)
    return agent.get_strategy()


@router.get("/recommendations")
def get_recommendations(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get job recommendations for current user."""
    from ...repositories.job_repo import JobRepository

    job_repo = JobRepository(db)
    jobs = job_repo.get_pending(min_score=0, user_id=user_id)
    engine = JobRecommendationEngine(db)
    return engine.rank_jobs(jobs)  # type: ignore[arg-type]


@router.get("/graph")
def get_graph(user_id: int = Depends(get_current_user_id)):
    """Get career graph."""
    graph = CareerGraph()
    from ...career.graph import CareerEdge, CareerNode

    roles = [
        ("junior_ml", "Junior ML Engineer", 1),
        ("ml_engineer", "ML Engineer", 2),
        ("senior_ml", "Senior ML Engineer", 3),
        ("staff_ml", "Staff ML Engineer", 4),
        ("principal_ml", "Principal ML Engineer", 5),
    ]
    for rid, label, level in roles:
        graph.add_node(CareerNode(id=rid, label=label, node_type="role", level=level))

    transitions = [
        ("junior_ml", "ml_engineer", 0.8, 0.3),
        ("ml_engineer", "senior_ml", 0.7, 0.4),
        ("senior_ml", "staff_ml", 0.5, 0.6),
        ("staff_ml", "principal_ml", 0.3, 0.8),
    ]
    for from_id, to_id, prob, diff in transitions:
        graph.add_edge(CareerEdge(from_node=from_id, to_node=to_id, probability=prob, difficulty=diff))

    return {
        "nodes": [n.to_dict() for n in graph.nodes.values()],
        "edges": [e.to_dict() for e in graph.edges],
    }


@router.post("/predict-interview")
def predict_interview(
    data: dict,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Predict interview probability for a job."""
    predictor = InterviewProbabilityPredictor(db)
    prediction = predictor.predict(
        fit_score=data.get("fit_score", 70),
        source=data.get("source", ""),
        company=data.get("company", ""),
    )
    return prediction
