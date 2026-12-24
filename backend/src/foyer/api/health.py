"""Unauthenticated health probe, outside the /api prefix (spec 8.2)."""

from fastapi import APIRouter

from foyer.api import schemas

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> schemas.Health:
    return schemas.Health()
