from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

from app.schemas.legal_basis import (
    LegalBasisCreate,
    LegalBasisPurpose,
    LegalBasisResponse,
    LegalBasisRevoke,
    LegalBasisType,
)
from app.schemas.publication import PublishRequest


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class UserResponse(BaseModel):
    id: int
    email: str
    role: str

    model_config = ConfigDict(from_attributes=True)


class AuditLogResponse(BaseModel):
    id: int
    timestamp: datetime
    actor: str
    action: str
    object: str
    result: str

    model_config = ConfigDict(from_attributes=True)


class DatasetResponse(BaseModel):
    id: int
    name: str
    original_filename: str
    file_size: int
    file_type: str
    columns: Dict[str, Any]
    row_count: int
    uploaded_by: str
    created_at: datetime
    data_class: Optional[str] = None
    quality_score: Optional[float] = None
    status: str = "uploaded"
    retention_until: Optional[date] = None
    published_at: Optional[datetime] = None
    published_by: Optional[str] = None
    expired_at: Optional[datetime] = None
    expired_by: Optional[str] = None
    description: Optional[str] = None
    column_semantics: Optional[Dict[str, str]] = None

    model_config = ConfigDict(from_attributes=True)


class DatasetMetadataUpdate(BaseModel):
    """Body of PATCH /api/datasets/{id}/metadata (contract 6.1).

    Types only; limits are checked in the handler so that role / ownership /
    state errors (403 / 404 / 409) come before 422, as the contract requires.
    """

    description: Optional[str] = None
    column_semantics: Optional[Dict[str, str]] = None


# ---------------------------------------------------------------------------
# Sprint 2 — profiling / PII schemas
# ---------------------------------------------------------------------------


class ColumnHistogram(BaseModel):
    bins: List[str]
    counts: List[int]


class ColumnProfile(BaseModel):
    name: str
    type: str  # 'string' | 'numeric' | 'datetime' | 'boolean'
    null_count: int
    null_percentage: float
    unique_count: int
    is_pii: bool
    pii_type: Optional[str] = None
    pii_confidence: Optional[float] = None
    min: Optional[Any] = None
    max: Optional[Any] = None
    mean: Optional[float] = None
    outliers_count: int
    future_dates_count: Optional[int] = 0
    histogram: Optional[ColumnHistogram] = None


class DatasetSummary(BaseModel):
    total_rows: int
    total_columns: int
    duplicate_rows_count: int
    rules_violated_count: int


class DatasetProfileResponse(BaseModel):
    dataset_id: int
    dataset_name: str
    data_class: str
    quality_score: float
    summary: DatasetSummary
    columns: List[ColumnProfile]


class PiiFinding(BaseModel):
    column_name: str
    pii_type: Optional[str] = None
    confidence: float
    sample_masked: Optional[str] = None
    detection_method: str
    user_confirmed: Optional[bool] = None
    corrected_pii_type: Optional[str] = None


class PiiUpdatePayload(BaseModel):
    user_confirmed: bool
    corrected_pii_type: Optional[str] = None


class PiiScanResponse(BaseModel):
    dataset_id: int
    dataset_name: str
    data_class: str
    pii_columns_count: int
    total_columns: int
    findings: List[PiiFinding]


class DatasetPIIResponse(BaseModel):
    dataset_id: int
    data_class: str
    pii_columns: List[ColumnProfile]


__all__ = [
    "LoginRequest",
    "TokenResponse",
    "UserResponse",
    "AuditLogResponse",
    "DatasetResponse",
    "LegalBasisCreate",
    "LegalBasisPurpose",
    "LegalBasisResponse",
    "LegalBasisRevoke",
    "LegalBasisType",
    "ColumnHistogram",
    "ColumnProfile",
    "DatasetSummary",
    "DatasetProfileResponse",
    "PiiFinding",
    "PiiUpdatePayload",
    "PiiScanResponse",
    "DatasetPIIResponse",
    "PublishRequest",
]
