"""Scheduled-refresh trigger (Task 1): POST /scraper/run.

The price pipeline is CLI-shaped (`python -m scraper.pipeline`), and
this endpoint is the same run behind an admin-only HTTP trigger so a
scheduler (cron, a platform timer, the admin panel) can fire it:

- mode="demo": parse the captured-shape fixture payloads and upsert
  them with source='scraper' — the refresh path that works in this
  environment, honestly labelled (fixture data is never 'live').
- mode="live": a genuine fetch attempt per platform. Blocked fetches
  are recorded as 'failed' price_fetch_jobs rows (the admin freshness
  panel shows them) and successful listings are written as 'live'.

Every run — success or failure — leaves a price_fetch_jobs audit row;
that is what "scheduled refresh" means here: a repeatable trigger plus
a visible history, not a hidden background scrape. Example scheduler
wiring lives in docs/DATA_SOURCES.md ("Scheduled refresh").
"""

import sys
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import ApiError
from ..db.base import get_db
from ..models.jobs import PriceFetchJob
from ..models.users import User
from ..schemas.admin import FetchJobOut
from .admin import _job_out

router = APIRouter(prefix="/scraper", tags=["scraper"])


class ScraperRunIn(BaseModel):
    mode: Literal["demo", "live"] = "demo"
    query: str = Field(default="milk", min_length=1, max_length=120)


def _ensure_scraper_importable() -> None:
    """Make the repo-root ``scraper`` package importable, in both
    layouts this code runs in:

    - repo checkout: ``<root>/scraper`` with the API under
      ``<root>/services/api``;
    - API container image: ``/app/scraper`` beside ``/app/app``
      (services/api/Dockerfile copies the package in — before that,
      /scraper/run could only answer 502 scraper_unavailable).

    Instead of assuming one fixed parent depth, walk up from this
    file and add every ancestor that actually contains the package
    (plus a ``services/api`` sibling when one exists, mirroring what
    scraper/store.py does for its own imports)."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "scraper" / "__init__.py").exists():
            if str(parent) not in sys.path:
                sys.path.insert(0, str(parent))
        api_dir = parent / "services" / "api"
        if (api_dir / "app").exists() and str(api_dir) not in sys.path:
            sys.path.insert(0, str(api_dir))


def _latest_job(db: Session, platform_name: str) -> PriceFetchJob | None:
    from app.models.catalog import Platform

    return db.scalar(
        select(PriceFetchJob)
        .join(Platform, PriceFetchJob.platform_id == Platform.id)
        .where(Platform.name == platform_name)
        .options(selectinload(PriceFetchJob.platform))
        .order_by(PriceFetchJob.created_at.desc())
    )


@router.post("/run", response_model=list[FetchJobOut])
def run_scraper(
    payload: ScraperRunIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    try:
        _ensure_scraper_importable()
        from scraper.collectors.blinkit import BlinkitCollector
        from scraper.collectors.zepto import ZeptoCollector
        from scraper.pipeline import FIXTURE_FILES, load_fixture
        from scraper.store import record_failure, record_run
    except Exception as exc:
        # The scraper package is not importable in every deployment
        # shape (e.g. an API image built without the repo-root package)
        # — that must surface as a clean JSON error, not a bare 500
        # (red-team Batch 1 side observation).
        raise ApiError(
            502,
            "scraper_unavailable",
            "The price-fetch pipeline is unavailable in this deployment.",
        ) from exc

    collector_classes = (BlinkitCollector, ZeptoCollector)
    jobs: list[PriceFetchJob] = []
    live_failures = 0
    for collector_cls in collector_classes:
        platform_name = collector_cls.platform_name
        if payload.mode == "demo":
            listings = load_fixture(
                collector_cls, FIXTURE_FILES[platform_name]
            )
            job = record_run(db, platform_name, listings, source="scraper")
        else:
            try:
                collector = collector_cls()
                listings = collector.fetch_with_retry(payload.query)
            except Exception as exc:  # noqa: BLE001 — any fetch failure
                # A blocked/unreachable platform is an expected outcome
                # of a live run from a datacenter network, not a server
                # fault: record the failed job for the freshness panel
                # and report gracefully below instead of a bare 500.
                live_failures += 1
                try:
                    record_failure(db, platform_name, str(exc))
                except Exception:  # noqa: BLE001 — never mask the 502
                    db.rollback()
                job = _latest_job(db, platform_name)
            else:
                job = record_run(db, platform_name, listings, source="live")
        if job is not None:
            jobs.append(job)
    if payload.mode == "live" and live_failures == len(collector_classes):
        raise ApiError(
            502,
            "live_fetch_unavailable",
            "Live price fetch is unavailable from this network right "
            "now — the platforms could not be reached. The failed "
            "attempts were recorded; demo-mode refresh still works.",
        )
    return [_job_out(j) for j in jobs]
