"""Background retention scheduler (UC-13, contract section 3).

Runs inside the backend process: one pass right at startup, then every
``RETENTION_CHECK_INTERVAL_SECONDS`` (default 3600). Disabled with
``RETENTION_SCHEDULER_ENABLED=false`` (set in tests by ``conftest.py``).

Manual one-off run without waiting for the interval::

    python -m app.services.retention
"""

import logging
import os
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

logger = logging.getLogger(__name__)

DEFAULT_INTERVAL_SECONDS = 3600

_scheduler = BackgroundScheduler()


def _retention_job() -> None:
    """Wrapper called by APScheduler; imports the service lazily."""
    from app.services.retention import run_retention_job

    try:
        run_retention_job()
    except Exception:
        logger.exception("Retention job failed")


def scheduler_enabled() -> bool:
    value = os.getenv("RETENTION_SCHEDULER_ENABLED", "true").strip().lower()
    return value not in ("false", "0", "no", "off")


def interval_seconds() -> int:
    raw = os.getenv("RETENTION_CHECK_INTERVAL_SECONDS", str(DEFAULT_INTERVAL_SECONDS))
    try:
        value = int(raw)
    except ValueError:
        value = 0
    if value <= 0:
        logger.warning(
            "Invalid RETENTION_CHECK_INTERVAL_SECONDS=%r, using %d",
            raw,
            DEFAULT_INTERVAL_SECONDS,
        )
        return DEFAULT_INTERVAL_SECONDS
    return value


def start_scheduler() -> None:
    """Start the retention scheduler unless RETENTION_SCHEDULER_ENABLED=false."""
    if not scheduler_enabled():
        logger.info("Retention scheduler disabled (RETENTION_SCHEDULER_ENABLED).")
        return
    if _scheduler.running:
        return

    seconds = interval_seconds()
    _scheduler.add_job(
        _retention_job,
        trigger="interval",
        seconds=seconds,
        next_run_time=datetime.now(),  # first pass right at startup
        id="retention_check",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    _scheduler.start()
    logger.info("Retention scheduler started (interval=%ds).", seconds)


def stop_scheduler() -> None:
    """Gracefully shut down the scheduler (called on app shutdown)."""
    if _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Retention scheduler stopped.")
