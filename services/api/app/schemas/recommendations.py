from pydantic import BaseModel

from .catalog import ProductOut


class RecommendationOut(ProductOut):
    """A marketplace product plus the engine's score and the
    human-readable reason it was picked (explainability is part of the
    feature — see docs/RECOMMENDATIONS.md)."""

    score: float
    reason: str


class RecommendationListResponse(BaseModel):
    count: int
    # True when the ranking actually used the caller's order history;
    # False for the guest / no-history popularity+savings fallback.
    personalized: bool
    results: list[RecommendationOut]
