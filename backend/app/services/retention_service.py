"""UC-13 Dataset Retention & Expiration service.

Handles:
- Scheduler-driven expiration of datasets whose retention_until < today
- Manual early expiration triggered by DataSteward
- Idempotent file deletion (EX2)
- Partial failure handling (EX1): if a file cannot be deleted the dataset status
  stays unchanged and a FAILURE event is written to the audit log.
"""

import os
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from app.audit import log_event
from app.models import Dataset, DatasetVersion, ExchangeRequest, ExchangeRequestStatus


def _delete_file(
    file_path: str,
    actor: str,
    dataset_id: int,
    db: Session,
) -> bool:
    """Delete a single physical file.

    Returns True on success or if the file is already missing (EX2).
    Returns False if deletion failed (EX1) — caller should abort expiration.
    """
    if not os.path.exists(file_path):
        # EX2: file already gone — idempotent, no error
        return True
    try:
        os.remove(file_path)
        log_event(
            actor=actor,
            action="DELETE",
            object=f"file:{file_path}",
            result="SUCCESS",
            db=db,
        )
        return True
    except OSError as exc:
        log_event(
            actor=actor,
            action="DELETE",
            object=f"file:{file_path}",
            result="FAILURE",
            db=db,
        )
        print(f"[RETENTION] Could not delete {file_path}: {exc}")
        return False


def expire_dataset(
    dataset: Dataset,
    db: Session,
    actor: str = "scheduler",
) -> dict:
    """Expire a single dataset: delete files, mark status, expire open requests.

    Args:
        dataset: Dataset ORM instance to expire.
        db: Active SQLAlchemy session.
        actor: Audit actor — "scheduler" for automatic, email for manual.

    Returns:
        dict with keys "success" (bool) and "detail" (str).
    """
    versions: list[DatasetVersion] = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset.id)
        .all()
    )

    # EX1: Try to delete every version file; abort if any deletion fails
    for version in versions:
        ok = _delete_file(version.file_path, actor, dataset.id, db)
        if not ok:
            # Status stays unchanged; caller retries on next run
            return {
                "success": False,
                "detail": (
                    f"Failed to delete file for version {version.id}; "
                    "will retry next run"
                ),
            }

    # All files gone (or were already missing) — mark dataset expired
    dataset.status = "expired"

    # Expire all open (pending / approved) exchange requests for this dataset
    open_requests: list[ExchangeRequest] = (
        db.query(ExchangeRequest)
        .filter(
            ExchangeRequest.dataset_id == dataset.id,
            ExchangeRequest.status.in_(
                [ExchangeRequestStatus.PENDING, ExchangeRequestStatus.APPROVED]
            ),
        )
        .all()
    )
    for req in open_requests:
        req.status = ExchangeRequestStatus.EXPIRED

    db.commit()

    log_event(
        actor=actor,
        action="EXPIRE",
        object=f"dataset:{dataset.id}",
        result="SUCCESS",
        db=db,
    )

    return {"success": True, "detail": f"Dataset {dataset.id} expired successfully"}


def run_retention_check(db: Optional[Session] = None) -> list[dict]:
    """Find and expire all datasets past their retention_until date.

    Safe to call in ENV=test with an injected db session (scheduler won't run there).
    Returns list of per-dataset results for observability / testing.
    """
    from app.database import SessionLocal  # local import avoids circular deps

    close_db = db is None
    if db is None:
        db = SessionLocal()

    results = []
    try:
        today = date.today()
        expired_datasets = (
            db.query(Dataset)
            .filter(
                Dataset.status == "published",
                Dataset.retention_until.isnot(None),
                Dataset.retention_until < today,
            )
            .all()
        )
        for ds in expired_datasets:
            result = expire_dataset(ds, db, actor="scheduler")
            results.append({"dataset_id": ds.id, **result})
    finally:
        if close_db:
            db.close()

    return results
