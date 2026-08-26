"""Tests for Career Graph, Outcome Learner, and Job Recommendations."""
import pytest
from src.career.graph import CareerGraph, CareerNode, CareerEdge, build_default_graph
from src.career.learning import OutcomeLearner
from src.career.recommendations import JobRecommendationEngine
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.models.job import Job


class TestCareerGraph:
    def test_add_nodes_and_edges(self):
        graph = CareerGraph()
        graph.add_node(CareerNode(id="a", label="A", node_type="role"))
        graph.add_node(CareerNode(id="b", label="B", node_type="role"))
        graph.add_edge(CareerEdge(from_node="a", to_node="b", probability=0.7, difficulty=0.3))

        assert len(graph.nodes) == 2
        assert len(graph.edges) == 1

    def test_get_neighbors(self):
        graph = CareerGraph()
        graph.add_node(CareerNode(id="a", label="A", node_type="role"))
        graph.add_node(CareerNode(id="b", label="B", node_type="role"))
        graph.add_edge(CareerEdge(from_node="a", to_node="b", probability=0.7, difficulty=0.3))

        neighbors = graph.get_neighbors("a")
        assert len(neighbors) == 1
        assert neighbors[0][0].id == "b"

    def test_find_path(self):
        graph = CareerGraph()
        graph.add_node(CareerNode(id="a", label="A", node_type="role"))
        graph.add_node(CareerNode(id="b", label="B", node_type="role"))
        graph.add_node(CareerNode(id="c", label="C", node_type="role"))
        graph.add_edge(CareerEdge(from_node="a", to_node="b", probability=0.7, difficulty=0.3))
        graph.add_edge(CareerEdge(from_node="b", to_node="c", probability=0.5, difficulty=0.4))

        path = graph.find_path("a", "c")
        assert path is not None
        assert len(path) == 2
        assert path[0][0].id == "b"
        assert path[1][0].id == "c"

    def test_find_path_no_route(self):
        graph = CareerGraph()
        graph.add_node(CareerNode(id="a", label="A", node_type="role"))
        graph.add_node(CareerNode(id="b", label="B", node_type="role"))

        path = graph.find_path("a", "b")
        assert path is None

    def test_skill_gaps(self):
        graph = CareerGraph()
        graph.add_node(CareerNode(id="role", label="Senior AI", node_type="role"))
        graph.add_node(CareerNode(id="skill1", label="LangChain", node_type="skill"))
        graph.add_node(CareerNode(id="skill2", label="PyTorch", node_type="skill"))
        graph.add_edge(CareerEdge(from_node="skill1", to_node="role", probability=0.8, difficulty=0.2))
        graph.add_edge(CareerEdge(from_node="skill2", to_node="role", probability=0.6, difficulty=0.4))

        gaps = graph.get_skill_gaps(["PyTorch"], "role")
        assert len(gaps) == 1
        assert gaps[0]["skill"] == "LangChain"

    def test_recommended_moves(self):
        graph = CareerGraph()
        graph.add_node(CareerNode(id="current", label="AI Engineer", node_type="role"))
        graph.add_node(CareerNode(id="target", label="Senior AI", node_type="role"))
        graph.add_edge(CareerEdge(from_node="current", to_node="target", probability=0.6, difficulty=0.4))

        moves = graph.get_recommended_moves("current")
        assert len(moves) == 1
        assert moves[0]["role"] == "Senior AI"

    def test_serialize_deserialize(self):
        graph = build_default_graph()
        data = graph.to_dict()
        graph2 = CareerGraph.from_dict(data)

        assert len(graph2.nodes) == len(graph.nodes)
        assert len(graph2.edges) == len(graph.edges)

    def test_default_graph(self):
        graph = build_default_graph()
        assert len(graph.nodes) > 10
        assert len(graph.edges) > 10

        # Check some expected nodes
        assert "role_senior" in graph.nodes
        assert "skill_langchain" in graph.nodes


@pytest.fixture
def rec_session():
    init_models()
    session = create_session()

    # Clean up
    session.query(Application).filter(
        Application.job_id.in_(
            session.query(Job.id).filter(Job.url.like("https://test-rec.example.com/%"))
        )
    ).delete(synchronize_session="fetch")
    session.query(Job).filter(Job.url.like("https://test-rec.example.com/%")).delete(synchronize_session="fetch")
    session.commit()

    # Create test jobs
    job1 = Job(
        title="AI Engineer — LLM Systems", company_name="AIStartup",
        source="RemoteOKScraper", location="Remote",
        url="https://test-rec.example.com/1", total_score=85,
    )
    job2 = Job(
        title="ML Engineer", company_name="BigTech",
        source="LinkedInBDScraper", location="Dhaka",
        url="https://test-rec.example.com/2", total_score=60,
    )
    session.add_all([job1, job2])
    session.commit()

    yield session
    session.close()


class TestJobRecommendations:
    def test_rank_jobs(self, rec_session):
        engine = JobRecommendationEngine(rec_session)
        jobs = [
            {"title": "AI Engineer", "company_name": "AIStartup", "source": "RemoteOKScraper", "total_score": 85},
            {"title": "ML Engineer", "company_name": "BigTech", "source": "LinkedInBDScraper", "total_score": 60},
        ]

        ranked = engine.rank_jobs(jobs, top_n=5)

        assert len(ranked) == 2
        assert all("interview_probability" in j for j in ranked)
        assert all("recommendation_score" in j for j in ranked)
        # Higher fit should rank higher
        assert ranked[0]["total_score"] >= ranked[1]["total_score"]

    def test_apply_order(self, rec_session):
        engine = JobRecommendationEngine(rec_session)
        jobs = [
            {"title": "AI Engineer", "company_name": "AIStartup", "total_score": 85},
        ]

        order = engine.get_apply_order(jobs, max_per_day=5)

        assert len(order) == 1
        assert order[0]["suggested_priority"] == 1


class TestOutcomeLearner:
    def test_get_feature_weights(self, rec_session):
        learner = OutcomeLearner(rec_session)
        weights = learner.get_feature_weights(days=60)

        assert "source" in weights
        assert "fit_score_range" in weights

    def test_improvement_suggestions(self, rec_session):
        learner = OutcomeLearner(rec_session)
        suggestions = learner.get_improvement_suggestions()

        assert isinstance(suggestions, list)
