"""Career Graph — models career progression as a graph.

Nodes represent roles/skills/industries. Edges represent transitions
with probability and difficulty scores. Used to identify skill gaps
and recommend career moves.
"""

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)


@dataclass
class CareerNode:
    """A node in the career graph."""

    id: str
    label: str
    node_type: str  # "role", "skill", "industry"
    level: int = 0  # Seniority level (0=junior, 5=principal)
    metadata: Dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "node_type": self.node_type,
            "level": self.level,
            "metadata": self.metadata,
        }


@dataclass
class CareerEdge:
    """An edge in the career graph representing a transition."""

    from_node: str
    to_node: str
    probability: float  # 0-1: likelihood of successful transition
    difficulty: float  # 0-1: how hard the transition is
    metadata: Dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "from_node": self.from_node,
            "to_node": self.to_node,
            "probability": self.probability,
            "difficulty": self.difficulty,
        }


class CareerGraph:
    """Career progression graph with skill gaps and path recommendations."""

    def __init__(self):
        self.nodes: Dict[str, CareerNode] = {}
        self.edges: List[CareerEdge] = []
        self._adjacency: Dict[str, List[CareerEdge]] = defaultdict(list)

    def add_node(self, node: CareerNode):
        """Add a node to the graph."""
        self.nodes[node.id] = node

    def add_edge(self, edge: CareerEdge):
        """Add an edge to the graph."""
        self.edges.append(edge)
        self._adjacency[edge.from_node].append(edge)

    def get_node(self, node_id: str) -> Optional[CareerNode]:
        return self.nodes.get(node_id)

    def get_neighbors(self, node_id: str) -> List[Tuple[CareerNode, CareerEdge]]:
        """Get neighboring nodes with their connecting edges."""
        result = []
        for edge in self._adjacency.get(node_id, []):
            neighbor = self.nodes.get(edge.to_node)
            if neighbor:
                result.append((neighbor, edge))
        return result

    def find_path(
        self,
        start_id: str,
        end_id: str,
        max_depth: int = 5,
    ) -> Optional[List[Tuple[CareerNode, CareerEdge]]]:
        """Find the best path between two nodes using BFS."""
        if start_id not in self.nodes or end_id not in self.nodes:
            return None

        visited: Set[str] = set()
        queue: List[Tuple[str, List[Tuple[CareerNode, CareerEdge]]]] = [(start_id, [])]

        while queue:
            current, path = queue.pop(0)
            if current == end_id:
                return path

            if current in visited or len(path) >= max_depth:
                continue
            visited.add(current)

            for neighbor, edge in self.get_neighbors(current):
                if neighbor.id not in visited:
                    queue.append((neighbor.id, path + [(neighbor, edge)]))

        return None

    def get_skill_gaps(
        self,
        current_skills: List[str],
        target_role: str,
    ) -> List[Dict]:
        """
        Identify skill gaps for a target role.

        Returns list of skills needed with gap size.
        """
        current_set = set(s.lower() for s in current_skills)
        gaps = []

        # Find all skills that connect to the target role
        for edge in self.edges:
            if edge.to_node == target_role:
                skill_node = self.nodes.get(edge.from_node)
                if skill_node and skill_node.node_type == "skill":
                    if skill_node.label.lower() not in current_set:
                        gaps.append(
                            {
                                "skill": skill_node.label,
                                "importance": edge.probability,
                                "difficulty": edge.difficulty,
                            }
                        )

        return sorted(gaps, key=lambda x: x["importance"], reverse=True)

    def get_recommended_moves(
        self,
        current_role: str,
        target_industry: Optional[str] = None,
    ) -> List[Dict]:
        """Get recommended career moves from current position."""
        if current_role not in self.nodes:
            return []

        moves = []
        for neighbor, edge in self.get_neighbors(current_role):
            # Filter by industry if specified
            if target_industry:
                if neighbor.node_type == "industry" and neighbor.label != target_industry:
                    continue

            moves.append(
                {
                    "role": neighbor.label,
                    "node_type": neighbor.node_type,
                    "probability": edge.probability,
                    "difficulty": edge.difficulty,
                    "score": edge.probability * (1 - edge.difficulty),
                }
            )

        return sorted(moves, key=lambda x: x["score"], reverse=True)

    def to_dict(self) -> dict:
        """Serialize the graph."""
        return {
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "edges": [e.to_dict() for e in self.edges],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CareerGraph":
        """Deserialize a graph."""
        graph = cls()
        for n in data.get("nodes", []):
            graph.add_node(CareerNode(**n))
        for e in data.get("edges", []):
            graph.add_edge(CareerEdge(**e))
        return graph


def build_default_graph() -> CareerGraph:
    """Build a default career graph for AI/ML engineers."""
    graph = CareerGraph()

    # Roles
    roles = [
        ("role_junior", "Junior AI Engineer", 0),
        ("role_mid", "AI Engineer", 2),
        ("role_senior", "Senior AI Engineer", 3),
        ("role_lead", "AI Lead", 4),
        ("role_principal", "Principal Engineer", 5),
        ("role_ml_eng", "ML Engineer", 2),
        ("role_ds", "Data Scientist", 2),
        ("role_mle", "MLOps Engineer", 2),
        ("role_researcher", "AI Researcher", 3),
    ]
    for rid, label, level in roles:
        graph.add_node(CareerNode(id=rid, label=label, node_type="role", level=level))

    # Skills
    skills = [
        ("skill_python", "Python", 0),
        ("skill_langchain", "LangChain", 1),
        ("skill_rag", "RAG", 1),
        ("skill_llm", "LLM", 1),
        ("skill_mlops", "MLOps", 2),
        ("skill_pytorch", "PyTorch", 1),
        ("skill_docker", "Docker", 1),
        ("skill_k8s", "Kubernetes", 2),
        ("skill_transformers", "Transformers", 2),
    ]
    for sid, label, level in skills:
        graph.add_node(CareerNode(id=sid, label=label, node_type="skill", level=level))

    # Industries
    industries = [
        ("ind_fintech", "Fintech"),
        ("ind_healthcare", "Healthcare"),
        ("ind_tech", "Big Tech"),
        ("ind_startup", "Startups"),
    ]
    for iid, label in industries:
        graph.add_node(CareerNode(id=iid, label=label, node_type="industry"))

    # Edges: Role transitions
    transitions = [
        ("role_junior", "role_mid", 0.8, 0.3),
        ("role_mid", "role_senior", 0.6, 0.5),
        ("role_senior", "role_lead", 0.4, 0.6),
        ("role_lead", "role_principal", 0.2, 0.8),
        ("role_mid", "role_ml_eng", 0.7, 0.3),
        ("role_mid", "role_ds", 0.5, 0.4),
        ("role_mid", "role_mle", 0.6, 0.3),
        ("role_senior", "role_researcher", 0.3, 0.7),
    ]
    for frm, to, prob, diff in transitions:
        graph.add_edge(CareerEdge(from_node=frm, to_node=to, probability=prob, difficulty=diff))

    # Edges: Skills to roles
    skill_edges = [
        ("skill_python", "role_mid", 0.9, 0.1),
        ("skill_langchain", "role_senior", 0.7, 0.3),
        ("skill_rag", "role_senior", 0.6, 0.4),
        ("skill_llm", "role_senior", 0.7, 0.3),
        ("skill_mlops", "role_mle", 0.8, 0.2),
        ("skill_pytorch", "role_ml_eng", 0.7, 0.3),
        ("skill_docker", "role_mle", 0.6, 0.3),
        ("skill_k8s", "role_lead", 0.5, 0.5),
        ("skill_transformers", "role_researcher", 0.6, 0.4),
    ]
    for frm, to, prob, diff in skill_edges:
        graph.add_edge(CareerEdge(from_node=frm, to_node=to, probability=prob, difficulty=diff))

    # Edges: Roles to industries
    for role_id, _, _ in roles:
        for ind_id, _ in industries:
            prob = 0.5 if role_id in ("role_senior", "role_lead") else 0.3
            graph.add_edge(CareerEdge(from_node=role_id, to_node=ind_id, probability=prob, difficulty=0.2))

    return graph
