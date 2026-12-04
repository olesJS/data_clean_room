from typing import List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.audit import log_event
from app.auth import require_role
from app.database import get_db
from app.models import AuditLog, Dataset, ExchangeRequest, User
from app.schemas import AuditLogResponse

router = APIRouter(tags=["audit"])


def _dataset_events(dataset_id: int, db: Session) -> List[AuditLog]:
    """Events of one dataset and of its exchange requests, oldest first."""
    # A missing dataset gives an empty list, even if refused calls named its id
    if db.get(Dataset, dataset_id) is None:
        return []

    requests = db.query(ExchangeRequest.id).filter(
        ExchangeRequest.dataset_id == dataset_id
    )
    refs = [f"dataset:{dataset_id}"] + [f"request:{rid}" for (rid,) in requests]
    # Exact ref or "ref:..." so that dataset:1 does not match dataset:12
    conditions = [AuditLog.object.in_(refs)] + [
        AuditLog.object.startswith(f"{ref}:") for ref in refs
    ]
    return (
        db.query(AuditLog)
        .filter(or_(*conditions))
        .order_by(AuditLog.timestamp.asc(), AuditLog.id.asc())
        .all()
    )


@router.get("/audit", response_model=List[AuditLogResponse])
@router.get("/api/audit", response_model=List[AuditLogResponse])
def get_audit_logs(
    dataset_id: Optional[int] = None,
    current_user: User = Depends(require_role("DataSteward")),
    db: Session = Depends(get_db),
):
    if dataset_id is None:
        logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).all()
    else:
        logs = _dataset_events(dataset_id, db)

    log_event(
        actor=current_user.email,
        action="GET_AUDIT",
        object="/audit",
        result="SUCCESS",
        db=db,
    )

    return logs
