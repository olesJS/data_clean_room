"""APScheduler-based background scheduler for the Data Clean Room.

The scheduler runs retention checks once per hour (configurable via
RETENTION_INTERVAL_HOURS env var, default 1).  It is **disabled** when
ENV=test so it never touches files or state during the test suite.
"""

import logging
import os

from apscheduler.schedulers.background import BackgroundScheduler

logger = logging.getLogger(__name__)

_scheduler = BackgroundScheduler()


def _retention_job() -> None:
    """Wrapper called by APScheduler; imports service lazily."""
    from app.services.retention_service import run_retention_check

    logger.info("[scheduler] Running retention check...")
    results = run_retention_check()
    if results:
        logger.info("[scheduler] Retention results: %s", results)
    else:
        logger.info("[scheduler] No datasets to expire.")


def start_scheduler() -> None:
    """Start the background scheduler unless ENV=test."""
    env = os.getenv("ENV", "development").lower()
    if env == "test":
        logger.info("[scheduler] Disabled in test environment.")
        return

    interval_hours = int(os.getenv("RETENTION_INTERVAL_HOURS", "1"))
    _scheduler.add_job(
        _retention_job,
        trigger="interval",
        hours=interval_hours,
        id="retention_check",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info(
        "[scheduler] Started retention scheduler (interval=%dh).", interval_hours
    )


def stop_scheduler() -> None:
    """Gracefully shut down the scheduler (called on app shutdown)."""
    if _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("[scheduler] Stopped.")
