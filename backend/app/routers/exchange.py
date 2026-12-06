import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.audit import log_event
from app.auth import get_current_user
from app.database import get_db
from app.models import (
    Dataset,
    DatasetVersion,
    DatasetVersionKind,
    ExchangeRequest,
    ExchangeRequestStatus,
    User,
)
from app.services.exchange_service import check_legal_basis

logger = logging.getLogger(__name__)

router = APIRouter(tags=["exchange"])


class CreateExchangeRequest(BaseModel):
    dataset_id: int
    purpose: str = Field(..., min_length=10, max_length=500)


class ReviewExchangeRequest(BaseModel):
    comment: Optional[str] = Field(None, max_length=500)


# GET /api/catalog lives in app/routers/catalog.py (UC-12, SCRUM-82)


@router.post("/api/requests", status_code=status.HTTP_201_CREATED)
def create_exchange_request(
    payload: CreateExchangeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Consumer requests access to a dataset."""
    actor = current_user.email
    path = request.url.path

    if current_user.role != "DataConsumer":
        log_event(
            actor=actor,
            action="ACCESS_DENIED",
            object=path,
            result="FORBIDDEN",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: only DataConsumer can create exchange requests",
        )

    # Check dataset existence and published status
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == payload.dataset_id, Dataset.status == "published")
        .first()
    )
    if not dataset:
        log_event(
            actor=actor,
            action="REQUEST_DATASET",
            object=f"dataset:{payload.dataset_id}",
            result="FAILURE",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Published dataset {payload.dataset_id} not found",
        )

    # Check duplicate pending request
    duplicate = (
        db.query(ExchangeRequest)
        .filter(
            ExchangeRequest.dataset_id == payload.dataset_id,
            ExchangeRequest.consumer_id == current_user.id,
            ExchangeRequest.status == ExchangeRequestStatus.PENDING,
        )
        .first()
    )
    if duplicate:
        log_event(
            actor=actor,
            action="REQUEST_DATASET",
            object=f"dataset:{payload.dataset_id}:duplicate",
            result="FAILURE",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending request already exists for this dataset",
        )

    req = ExchangeRequest(
        dataset_id=payload.dataset_id,
        consumer_id=current_user.id,
        purpose=payload.purpose,
        status=ExchangeRequestStatus.PENDING,
    )
    db.add(req)
    db.commit()
    db.refresh(req)

    log_event(
        actor=actor,
        action="REQUEST",
        object=f"dataset:{dataset.id}",
        result="SUCCESS",
        db=db,
    )

    return {
        "id": req.id,
        "dataset_id": req.dataset_id,
        "purpose": req.purpose,
        "status": req.status.value,
        "created_at": req.created_at.isoformat(),
    }


@router.get("/api/requests")
def list_exchange_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    """List exchange requests based on role:

    - Consumer: own requests
    - Steward: all requests
    - Provider: requests on datasets owned by this provider
    """
    if current_user.role == "DataConsumer":
        query = db.query(ExchangeRequest).filter(
            ExchangeRequest.consumer_id == current_user.id
        )
    elif current_user.role == "DataSteward":
        query = db.query(ExchangeRequest)
    elif current_user.role == "DataProvider":
        query = (
            db.query(ExchangeRequest)
            .join(Dataset)
            .filter(Dataset.uploaded_by == current_user.email)
        )
    else:
        query = db.query(ExchangeRequest).filter(ExchangeRequest.id == -1)

    requests = query.order_by(ExchangeRequest.created_at.desc()).all()
    results = []
    for r in requests:
        results.append(
            {
                "id": r.id,
                "dataset_id": r.dataset_id,
                "dataset_name": r.dataset.name if r.dataset else None,
                "consumer_id": r.consumer_id,
                "consumer_email": r.consumer.email if r.consumer else None,
                "purpose": r.purpose,
                "status": r.status.value,
                "review_comment": r.review_comment,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
            }
        )
    return results


@router.post("/api/requests/{request_id}/approve")
def approve_exchange_request(
    request_id: int,
    payload: ReviewExchangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Dataset owner (DataProvider) approves request after checking legal basis."""
    if current_user.role != "DataProvider":
        log_event(
            actor=current_user.email,
            action="ACCESS_DENIED",
            object=f"request:{request_id}",
            result="FORBIDDEN",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the dataset owner can review requests",
        )

    req = (
        db.query(ExchangeRequest).filter(ExchangeRequest.id == request_id).first()
    )
    if not req or not req.dataset or req.dataset.uploaded_by != current_user.email:
        # Same record for a foreign and a missing request (PO Decision 8)
        log_event(
            actor=current_user.email,
            action="REQUEST_APPROVED",
            object=f"request:{request_id}",
            result="FAILURE",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Request {request_id} not found",
        )

    if req.dataset.status == "expired":
        log_event(
            actor=current_user.email,
            action="DENY",
            object=f"request:{req.id}",
            result="FAILURE",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot approve request: dataset has expired",
        )

    if req.status != ExchangeRequestStatus.PENDING:
        log_event(
            actor=current_user.email,
            action="REQUEST_APPROVED",
            object=f"request:{req.id}",
            result="CONFLICT",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Request is already resolved with status {req.status.value}",
        )

    # Check legal basis with purpose matching
    lb_check = check_legal_basis(req.dataset, req.purpose, db)
    if not lb_check.ok:
        log_event(
            actor=current_user.email,
            action="DENY",
            object=f"request:{req.id}",
            result="FAILURE",
            db=db,
        )
        detail_msg = f"Cannot approve request: legal basis invalid ({lb_check.reason})"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail_msg,
        )

    req.status = ExchangeRequestStatus.APPROVED
    req.reviewed_by = current_user.id
    req.review_comment = payload.comment
    req.reviewed_at = datetime.now(timezone.utc)
    db.commit()

    log_event(
        actor=current_user.email,
        action="REQUEST_APPROVED",
        object=f"request:{req.id}",
        result="SUCCESS",
        db=db,
    )

    return {
        "id": req.id,
        "status": req.status.value,
        "reviewed_at": req.reviewed_at.isoformat(),
    }


@router.post("/api/requests/{request_id}/reject")
def reject_exchange_request(
    request_id: int,
    payload: ReviewExchangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Dataset owner (DataProvider) rejects request."""
    if current_user.role != "DataProvider":
        log_event(
            actor=current_user.email,
            action="ACCESS_DENIED",
            object=f"request:{request_id}",
            result="FORBIDDEN",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the dataset owner can review requests",
        )

    req = (
        db.query(ExchangeRequest).filter(ExchangeRequest.id == request_id).first()
    )
    if not req or not req.dataset or req.dataset.uploaded_by != current_user.email:
        # Same record for a foreign and a missing request (PO Decision 8)
        log_event(
            actor=current_user.email,
            action="REQUEST_REJECTED",
            object=f"request:{request_id}",
            result="FAILURE",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Request {request_id} not found",
        )

    if req.dataset.status == "expired":
        log_event(
            actor=current_user.email,
            action="DENY",
            object=f"request:{req.id}",
            result="FAILURE",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot reject request: dataset has expired",
        )

    if req.status != ExchangeRequestStatus.PENDING:
        log_event(
            actor=current_user.email,
            action="REQUEST_REJECTED",
            object=f"request:{req.id}",
            result="CONFLICT",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Request is already resolved with status {req.status.value}",
        )

    req.status = ExchangeRequestStatus.REJECTED
    req.reviewed_by = current_user.id
    req.review_comment = payload.comment
    req.reviewed_at = datetime.now(timezone.utc)
    db.commit()

    log_event(
        actor=current_user.email,
        action="REQUEST_REJECTED",
        object=f"request:{req.id}",
        result="SUCCESS",
        db=db,
    )

    return {
        "id": req.id,
        "status": req.status.value,
        "reviewed_at": req.reviewed_at.isoformat(),
    }


@router.get("/api/requests/{request_id}/download")
def download_clean_dataset(
    request_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Consumer downloads clean anonymized dataset for approved request."""
    path = request.url.path
    req = (
        db.query(ExchangeRequest).filter(ExchangeRequest.id == request_id).first()
    )
    # PO Decision 8: If request not found OR belongs to another consumer -> 404
    if not req or req.consumer_id != current_user.id:
        log_event(
            actor=current_user.email,
            action="ACCESS_DENIED",
            object=path,
            result="FAILURE",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Request {request_id} not found",
        )

    # UC-13 EX3 (contract 4): files are gone for good -> 410, not 403, so the UI
    # can tell "deleted after retention" apart from a legal-basis denial
    if req.status == ExchangeRequestStatus.EXPIRED or (
        req.dataset and req.dataset.status == "expired"
    ):
        log_event(
            actor=current_user.email,
            action="DENY",
            object=f"request:{req.id}:expired",
            result="FAILURE",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Dataset expired: retention period ended, files were deleted",
        )

    # UC-10 AC2: repeat downloads are allowed while the legal basis is valid
    # and retention has not ended (expired is handled above with 410)
    if req.status not in (
        ExchangeRequestStatus.APPROVED,
        ExchangeRequestStatus.DOWNLOADED,
    ):
        log_event(
            actor=current_user.email,
            action="DENY",
            object=f"request:{req.id}",
            result="FORBIDDEN",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Cannot download: request is in status {req.status.value}",
        )

    # Re-check legal basis before download
    lb_check = check_legal_basis(req.dataset, req.purpose, db)
    if not lb_check.ok:
        log_event(
            actor=current_user.email,
            action="DENY",
            object=f"request:{req.id}:{lb_check.reason}",
            result="FAILURE",
            db=db,
        )
        err_msg = f"Legal basis is no longer valid ({lb_check.reason})"
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=err_msg,
        )

    # Locate clean DatasetVersion (RAW is NEVER served!)
    clean_version = (
        db.query(DatasetVersion)
        .filter(
            DatasetVersion.dataset_id == req.dataset_id,
            DatasetVersion.kind == DatasetVersionKind.CLEAN,
        )
        .first()
    )
    if not clean_version or not os.path.exists(clean_version.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clean version of dataset is not available yet",
        )

    # Update status to DOWNLOADED per UC-10 (first download only)
    if req.status != ExchangeRequestStatus.DOWNLOADED:
        req.status = ExchangeRequestStatus.DOWNLOADED
        db.commit()

    log_event(
        actor=current_user.email,
        action="DOWNLOAD",
        object=f"dataset:{req.dataset_id}:clean",
        result="SUCCESS",
        db=db,
    )

    base = os.path.splitext(req.dataset.name)[0]
    ext = req.dataset.file_type.lower() if req.dataset.file_type else "csv"
    media = "application/json" if ext == "json" else "text/csv"
    filename = f"{base}_clean.{ext}"
    return FileResponse(
        clean_version.file_path,
        filename=filename,
        media_type=media,
        headers={"Cache-Control": "no-store"},
    )
