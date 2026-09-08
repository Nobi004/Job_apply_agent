"""Routes/__init__.py"""

from .applications import router as applications_router
from .ats import router as ats_router
from .career import router as career_router
from .health import router as health_router
from .intelligence import router as intelligence_router
from .jobs import router as jobs_router
from .networking import router as networking_router
from .orchestration import router as orchestration_router
from .outreach import router as outreach_router
from .policy import router as policy_router

__all__ = [
    "jobs_router",
    "applications_router",
    "career_router",
    "networking_router",
    "policy_router",
    "health_router",
    "ats_router",
    "intelligence_router",
    "outreach_router",
    "orchestration_router",
]
