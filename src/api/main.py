"""FastAPI application entry point."""
from fastapi import FastAPI

from .routes import (
    health_router,
    jobs_router,
    applications_router,
    career_router,
    networking_router,
    policy_router,
)
from .routes.auth import router as auth_router
from .routes.billing import router as billing_router
from .routes.dashboard import router as dashboard_router
from .routes.notifications import router as notifications_router

app = FastAPI(
    title="CareerOS API",
    description="AI Career Agent Platform - Optimizing for interview probability",
    version="6.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Include routers
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(billing_router)
app.include_router(dashboard_router)
app.include_router(jobs_router)
app.include_router(applications_router)
app.include_router(career_router)
app.include_router(networking_router)
app.include_router(policy_router)
app.include_router(notifications_router)


@app.get("/")
def root():
    return {
        "name": "CareerOS API",
        "version": "5.0.0",
        "docs": "/docs",
    }
