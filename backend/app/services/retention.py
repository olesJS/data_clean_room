"""UC-13 Dataset Retention & Expiration service.

Contract: docs/api/contract-sprint-4-uc12-uc13.md, sections 2, 3, 5.

Shared by the background scheduler and ``POST /api/datasets/{id}/expire``:

- delete the files of every dataset version (raw, clean) and ``Dataset.file_path``
  if it is not one of them;
- only if every file is gone (deleted now or already missing, EX2) mark the
  dataset ``expired`` (with ``expired_at`` / ``expired_by``) and move its
  pending / approved / downloaded exchange requests to ``expired``;
- if a file cannot be deleted (EX1) the dataset status is left unchanged,
  ``DELETE`` / ``FAILURE`` is audited and the next run retries.

Metadata rows (``datasets``, ``dataset_versions``) are never deleted.

Manual one-off run of the whole job (demo, manual tests)::

    python -m app.services.retention
"""

import logging
import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.audit import log_event
from app.models import (
    Dataset,
    DatasetVersion,
    ExchangeRequest,
    ExchangeRequestStatus,
    utc_now,
)

logger = logging.getLogger(__name__)

SCHEDULER_INITIATOR = "scheduler"

# Request statuses that move to ``expired`` together with the dataset.
# ``rejected`` is a final decision and stays as is (contract 1.2).
EXPIRABLE_REQUEST_STATUSES = (
    ExchangeRequestStatus.PENDING,
    ExchangeRequestStatus.APPROVED,
    ExchangeRequestStatus.DOWNLOADED,
)


EXPIRED_DETAIL = "Dataset is expired"


def ensure_dataset_not_expired(
    dataset: Dataset, actor: str, action: str, db: Session
) -> None:
    """409 for actions on an expired dataset (contract 4, TC-N13.6).

    Call it only AFTER the endpoint's own access checks, so that roles and
    users without access keep getting 403 / 404 and never learn the state.
    """
    if dataset.status != "expired":
        return
    log_event(
        actor=actor,
        action=action,
        object=f"dataset:{dataset.id}",
        result="CONFLICT",
        db=db,
    )
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=EXPIRED_DETAIL)


@dataclass
class ExpireResult:
    dataset_id: int
    success: bool
    expired_at: Optional[datetime] = None
    expired_by: Optional[str] = None
    deleted_versions: list[dict] = field(default_factory=list)
    expired_requests: list[int] = field(default_factory=list)

    def to_response(self) -> dict:
        """Response body of ``POST /api/datasets/{id}/expire`` (contract 2)."""
        return {
            "dataset_id": self.dataset_id,
            "status": "expired",
            "expired_at": self.expired_at.replace(tzinfo=None).isoformat(
                timespec="seconds"
            ),
            "expired_by": self.expired_by,
            "deleted_versions": self.deleted_versions,
            "expired_requests": self.expired_requests,
        }


def _remove_file(path: str) -> str:
    """Returns "deleted", "missing" (EX2) or "failed" (EX1)."""
    if not os.path.exists(path):
        return "missing"
    try:
        os.remove(path)
        return "deleted"
    except OSError as exc:
        logger.warning("Retention: could not delete a dataset file: %s", exc)
        return "failed"


def _files_to_delete(
    dataset: Dataset, versions: list[DatasetVersion]
) -> list[tuple[str, str, Optional[DatasetVersion]]]:
    """(path, audit object, version) for every file of the dataset.

    Audit objects never contain server paths (contract 5).
    """
    files = [
        (
            v.file_path,
            f"dataset:{dataset.id}:version:{v.id}:{v.kind.value}",
            v,
        )
        for v in versions
    ]
    version_paths = {v.file_path for v in versions}
    if dataset.file_path and dataset.file_path not in version_paths:
        files.append((dataset.file_path, f"dataset:{dataset.id}:file", None))
    return files


def expire_dataset(
    db: Session,
    dataset: Dataset,
    initiator: str = SCHEDULER_INITIATOR,
) -> ExpireResult:
    """Expire one dataset (contract 3, "order for one dataset").

    Args:
        db: Active SQLAlchemy session.
        dataset: Dataset to expire. The caller checks that it is ``published``.
        initiator: Audit actor — ``scheduler`` or the Steward's email.
    """
    versions = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset.id)
        .order_by(DatasetVersion.id)
        .all()
    )

    # 1) Delete files; stop at the first failure (EX1), status stays unchanged
    deleted_versions = []
    for path, audit_object, version in _files_to_delete(dataset, versions):
        outcome = _remove_file(path)
        if outcome == "missing":
            continue
        log_event(
            actor=initiator,
            action="DELETE",
            object=audit_object,
            result="SUCCESS" if outcome == "deleted" else "FAILURE",
            db=db,
        )
        if outcome == "failed":
            return ExpireResult(dataset_id=dataset.id, success=False)
        if version is not None:
            deleted_versions.append(
                {"version_id": version.id, "kind": version.kind.value}
            )

    # 2) + 3) Dataset and open requests -> expired, in one transaction
    expired_at = utc_now()
    dataset.status = "expired"
    dataset.expired_at = expired_at
    dataset.expired_by = initiator

    requests = (
        db.query(ExchangeRequest)
        .filter(
            ExchangeRequest.dataset_id == dataset.id,
            ExchangeRequest.status.in_(EXPIRABLE_REQUEST_STATUSES),
        )
        .order_by(ExchangeRequest.id)
        .all()
    )
    for req in requests:
        req.status = ExchangeRequestStatus.EXPIRED
    db.commit()

    # 4) Audit
    log_event(
        actor=initiator,
        action="EXPIRE",
        object=f"dataset:{dataset.id}",
        result="SUCCESS",
        db=db,
    )
    for req in requests:
        log_event(
            actor=initiator,
            action="EXPIRE",
            object=f"request:{req.id}",
            result="SUCCESS",
            db=db,
        )

    return ExpireResult(
        dataset_id=dataset.id,
        success=True,
        expired_at=expired_at,
        expired_by=initiator,
        deleted_versions=deleted_versions,
        expired_requests=[req.id for req in requests],
    )


def run_retention(
    db: Session,
    today: Optional[date] = None,
    initiator: str = SCHEDULER_INITIATOR,
) -> list[ExpireResult]:
    """Expire every published dataset whose ``retention_until < today`` (UTC).

    A failure on one dataset does not stop the others; expired datasets are
    never selected again, so repeated runs are idempotent.
    """
    if today is None:
        today = datetime.now(timezone.utc).date()

    datasets = (
        db.query(Dataset)
        .filter(
            Dataset.status == "published",
            Dataset.retention_until.isnot(None),
            Dataset.retention_until < today,
        )
        .order_by(Dataset.id)
        .all()
    )

    results = []
    for dataset in datasets:
        dataset_id = dataset.id
        try:
            results.append(expire_dataset(db, dataset, initiator))
        except Exception:
            db.rollback()
            logger.exception("Retention: failed to expire dataset %s", dataset_id)
            results.append(ExpireResult(dataset_id=dataset_id, success=False))
    return results


def run_retention_job() -> list[ExpireResult]:
    """One full pass with its own DB session (scheduler and CLI entry point)."""
    from app.database import SessionLocal  # local import avoids circular deps

    db = SessionLocal()
    try:
        results = run_retention(db)
    finally:
        db.close()

    failed = [r.dataset_id for r in results if not r.success]
    logger.info(
        "Retention run: %d dataset(s) expired, %d failed%s",
        len(results) - len(failed),
        len(failed),
        f" (ids: {failed})" if failed else "",
    )
    return results


def main() -> int:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    results = run_retention_job()
    return 1 if any(not r.success for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
