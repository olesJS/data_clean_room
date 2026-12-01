"""UC-08 / UC-12 (SCRUM-82): dataset catalog and catalog card.

Contract: docs/api/contract-sprint-4-uc12-uc13.md, sections 6.2 and 6.3.

Never returned to anyone here: profile_json, pii_json, file paths, sha256,
legal basis document_ref / revoked_reason / entered_by, raw data.
"""

from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.audit import log_event
from app.auth import get_current_user
from app.database import get_db
from app.models import Dataset, DatasetVersionKind, User

router = APIRouter(tags=["catalog"])

# Methods after which column values become strings (contract 6.3)
STRING_METHODS = {"mask", "hmac", "generalize"}


class DataClass(str, Enum):
    INTERNAL = "Internal"
    CONFIDENTIAL = "Confidential"
    PERSONAL = "Personal"


def _iso(value: Optional[date | datetime]) -> Optional[str]:
    return value.isoformat() if value is not None else None


def _methods(dataset: Dataset) -> List[Dict[str, str]]:
    return [
        {"column": m.column_name, "method": m.method.value}
        for m in dataset.anonymization_methods
    ]


def legal_basis_status(dataset: Dataset) -> str:
    """Summary badge for the list: active / revoked / expired / none."""
    statuses = {entry.status for entry in dataset.legal_bases}
    if not statuses:
        return "none"
    if "active" in statuses:
        return "active"
    if "revoked" in statuses:
        return "revoked"
    return "expired"


@router.get("/api/catalog")
def get_catalog(
    q: Optional[str] = Query(None, max_length=100),
    data_class: Optional[DataClass] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Published datasets for every role, with search and class filter."""
    query = db.query(Dataset).filter(Dataset.status == "published")

    term = (q or "").strip()
    if term:
        query = query.filter(
            func.lower(Dataset.name).contains(term.lower(), autoescape=True)
        )
    if data_class is not None:
        query = query.filter(Dataset.data_class == data_class.value)

    datasets = query.order_by(
        Dataset.published_at.desc(), Dataset.created_at.desc(), Dataset.id.desc()
    ).all()

    return [
        {
            "id": d.id,
            "name": d.name,
            "description": d.description,
            "data_class": d.data_class,
            "row_count": d.row_count,
            "quality_score": d.quality_score,
            "anonymization_methods": _methods(d),
            "uploaded_by": d.uploaded_by,
            "created_at": _iso(d.created_at),
            "published_at": _iso(d.published_at),
            "retention_until": _iso(d.retention_until),
            "legal_basis_status": legal_basis_status(d),
        }
        for d in datasets
    ]


def _can_view_card(dataset: Dataset, user: User) -> bool:
    if dataset.status == "published":
        return True
    if user.role == "DataSteward":
        return True
    return user.role == "DataProvider" and dataset.uploaded_by == user.email


def _sees_raw_version(dataset: Dataset, user: User) -> bool:
    if user.role == "DataSteward":
        return True
    return user.role == "DataProvider" and dataset.uploaded_by == user.email


@router.get("/api/catalog/{dataset_id}")
def get_catalog_card(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Catalog card of one dataset (UC-12 AC1-AC3, EX1/EX2)."""
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if dataset is None or not _can_view_card(dataset, current_user):
        log_event(
            actor=current_user.email,
            action="VIEW_CARD",
            object=f"dataset:{dataset_id}",
            result="FAILURE",
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found."
        )

    methods = _methods(dataset)
    method_by_column = {m["column"]: m["method"] for m in methods}
    semantics = dataset.column_semantics or {}

    columns = []
    for name, dtype in (dataset.columns or {}).items():
        method = method_by_column.get(name)
        columns.append(
            {
                "name": name,
                "type": "string" if method in STRING_METHODS else dtype,
                "semantics": semantics.get(name),
                "method": method,
            }
        )

    legal_basis = [
        {
            "id": entry.id,
            "type": entry.type.value,
            "purpose": entry.purpose.value,
            "date": _iso(entry.date),
            "valid_until": _iso(entry.valid_until),
            "status": entry.status,
            "revoked_at": _iso(entry.revoked_at),
        }
        for entry in sorted(
            dataset.legal_bases,
            key=lambda e: (e.created_at or datetime.min, e.id),
            reverse=True,
        )
    ]

    show_raw = _sees_raw_version(dataset, current_user)
    versions = []
    for v in sorted(
        dataset.versions, key=lambda v: (v.created_at or datetime.min, v.id)
    ):
        if v.kind == DatasetVersionKind.RAW and not show_raw:
            continue
        item = {
            "kind": v.kind.value,
            "row_count": v.row_count,
            "created_at": _iso(v.created_at),
        }
        if v.kind == DatasetVersionKind.CLEAN:
            item["methods"] = methods
        versions.append(item)

    return {
        "id": dataset.id,
        "name": dataset.name,
        "description": dataset.description,
        "status": dataset.status,
        "data_class": dataset.data_class,
        "quality_score": dataset.quality_score,
        "row_count": dataset.row_count,
        "file_type": dataset.file_type,
        "uploaded_by": dataset.uploaded_by,
        "created_at": _iso(dataset.created_at),
        "published_at": _iso(dataset.published_at),
        "retention_until": _iso(dataset.retention_until),
        "expired_at": _iso(dataset.expired_at),
        "columns": columns,
        "legal_basis": legal_basis,
        "versions": versions,
        "anonymization_methods": methods,
    }
