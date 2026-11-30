from datetime import date, timedelta
from unittest.mock import patch

from app.models import (
    AuditLog,
    Dataset,
    DatasetVersion,
    DatasetVersionKind,
    ExchangeRequest,
    ExchangeRequestStatus,
    User,
)
from app.scheduler import _scheduler, start_scheduler
from app.services.retention_service import expire_dataset, run_retention_check


def _create_published_dataset(db_session, tmp_path, retention_until=None):
    raw_file = tmp_path / "raw.csv"
    clean_file = tmp_path / "clean.csv"
    raw_file.write_text("id,name\n1,Alice\n", encoding="utf-8")
    clean_file.write_text("id,name\n1,***\n", encoding="utf-8")

    ds = Dataset(
        name="retention_test.csv",
        original_filename="retention_test.csv",
        file_path=str(raw_file),
        file_size=raw_file.stat().st_size,
        file_type="csv",
        columns={"id": "int64", "name": "object"},
        row_count=1,
        uploaded_by="provider@example.com",
        status="published",
        retention_until=retention_until,
    )
    db_session.add(ds)
    db_session.commit()
    db_session.refresh(ds)

    v_raw = DatasetVersion(
        dataset_id=ds.id,
        kind=DatasetVersionKind.RAW,
        file_path=str(raw_file),
        sha256="a" * 64,
        row_count=1,
    )
    v_clean = DatasetVersion(
        dataset_id=ds.id,
        kind=DatasetVersionKind.CLEAN,
        file_path=str(clean_file),
        sha256="b" * 64,
        row_count=1,
    )
    db_session.add_all([v_raw, v_clean])
    db_session.commit()
    return ds, raw_file, clean_file


def test_scheduler_expires_dataset_with_past_retention_until(db_session, tmp_path):
    past_date = date.today() - timedelta(days=1)
    ds, raw_file, clean_file = _create_published_dataset(
        db_session, tmp_path, retention_until=past_date
    )
    consumer = (
        db_session.query(User).filter(User.email == "consumer@example.com").first()
    )
    req_pending = ExchangeRequest(
        dataset_id=ds.id,
        consumer_id=consumer.id,
        purpose="analytics",
        status=ExchangeRequestStatus.PENDING,
    )
    req_approved = ExchangeRequest(
        dataset_id=ds.id,
        consumer_id=consumer.id,
        purpose="research",
        status=ExchangeRequestStatus.APPROVED,
    )
    db_session.add_all([req_pending, req_approved])
    db_session.commit()

    results = run_retention_check(db=db_session)
    assert any(r["dataset_id"] == ds.id and r["success"] for r in results)

    db_session.refresh(ds)
    db_session.refresh(req_pending)
    db_session.refresh(req_approved)

    assert not raw_file.exists()
    assert not clean_file.exists()
    assert ds.status == "expired"
    assert req_pending.status == ExchangeRequestStatus.EXPIRED
    assert req_approved.status == ExchangeRequestStatus.EXPIRED

    # Metadata (Dataset & DatasetVersion) must be preserved
    versions = (
        db_session.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == ds.id)
        .all()
    )
    assert len(versions) == 2

    # Audit events DELETE + EXPIRE with actor="scheduler"
    audits = (
        db_session.query(AuditLog)
        .filter(AuditLog.actor == "scheduler")
        .all()
    )
    actions = [a.action for a in audits]
    assert "DELETE" in actions
    assert "EXPIRE" in actions


def test_manual_expire_steward_success(client, db_session, tmp_path, steward_token):
    ds, raw_file, clean_file = _create_published_dataset(
        db_session, tmp_path, retention_until=date.today() + timedelta(days=30)
    )
    res = client.post(
        f"/api/datasets/{ds.id}/expire",
        headers={"Authorization": f"Bearer {steward_token}"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "expired"
    assert not raw_file.exists()
    assert not clean_file.exists()


def test_manual_expire_forbidden_for_non_steward(
    client, db_session, tmp_path, consumer_token, provider_token
):
    ds, _, _ = _create_published_dataset(db_session, tmp_path)
    for token in (consumer_token, provider_token):
        res = client.post(
            f"/api/datasets/{ds.id}/expire",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 403


def test_expire_missing_files_idempotent(db_session, tmp_path):
    ds, raw_file, clean_file = _create_published_dataset(db_session, tmp_path)
    raw_file.unlink()
    clean_file.unlink()

    result = expire_dataset(ds, db_session, actor="scheduler")
    assert result["success"] is True
    db_session.refresh(ds)
    assert ds.status == "expired"


def test_expire_file_delete_failure_ex1(db_session, tmp_path):
    ds, raw_file, clean_file = _create_published_dataset(db_session, tmp_path)
    with patch("app.services.retention_service.os.remove", side_effect=OSError("perm")):
        result = expire_dataset(ds, db_session, actor="scheduler")

    assert result["success"] is False
    db_session.refresh(ds)
    assert ds.status == "published"

    fail_audit = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.actor == "scheduler",
            AuditLog.action == "DELETE",
            AuditLog.result == "FAILURE",
        )
        .first()
    )
    assert fail_audit is not None


def test_expire_consumer_download_and_approve_ex3(
    client, db_session, tmp_path, consumer_token, provider_token
):
    ds, _, _ = _create_published_dataset(db_session, tmp_path)
    consumer = (
        db_session.query(User).filter(User.email == "consumer@example.com").first()
    )
    req_approved = ExchangeRequest(
        dataset_id=ds.id,
        consumer_id=consumer.id,
        purpose="analytics",
        status=ExchangeRequestStatus.APPROVED,
    )
    req_pending = ExchangeRequest(
        dataset_id=ds.id,
        consumer_id=consumer.id,
        purpose="research",
        status=ExchangeRequestStatus.PENDING,
    )
    db_session.add_all([req_approved, req_pending])
    db_session.commit()

    ds.status = "expired"
    db_session.commit()

    res_dl = client.get(
        f"/api/requests/{req_approved.id}/download",
        headers={"Authorization": f"Bearer {consumer_token}"},
    )
    assert res_dl.status_code == 403

    res_app = client.post(
        f"/api/requests/{req_pending.id}/approve",
        json={"comment": "try"},
        headers={"Authorization": f"Bearer {provider_token}"},
    )
    assert res_app.status_code == 409


def test_scheduler_disabled_in_test_env():
    start_scheduler()
    assert not _scheduler.running
