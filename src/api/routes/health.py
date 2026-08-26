"""Health check routes."""
from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health_check():
    return {"status": "ok"}


@router.get("/version")
def version():
    return {"version": "5.0.0", "name": "CareerOS"}
