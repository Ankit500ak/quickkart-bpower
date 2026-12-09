"""Recommendations endpoint (public, personalises when logged in).

GET /api/v1/recommendations — ranked by the signal-weighted engine in
app/services/recommendations.py (see docs/RECOMMENDATIONS.md). Guests
and users without order history get the popularity + savings ranking;
the `personalized` flag in the response says which ranking was used.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.deps import get_optional_user
from ..db.base import get_db
from ..models.users import User
from ..schemas.recommendations import RecommendationListResponse
from ..services.recommendations import build_recommendations

router = APIRouter(tags=["recommendations"])


@router.get("/recommendations", response_model=RecommendationListResponse)
def recommendations(
    limit: int = Query(default=10, ge=1, le=30),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    personalized, results = build_recommendations(db, current_user, limit)
    return RecommendationListResponse(
        count=len(results), personalized=personalized, results=results
    )
