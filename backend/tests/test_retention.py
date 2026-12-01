"""UC-13: retention & expiration (contract-sprint-4-uc12-uc13.md, sections 2-5)."""

from datetime import date, timedelta
from unittest.mock import patch

import pytest

from app import scheduler
from app.models import (
    AuditLog,
    Dataset,
    DatasetVersion,
    DatasetVersionKind,
    ExchangeRequest,
    ExchangeRequestStatus,
    User,
)
from app.services import retention
from app.services.retention import expire_dataset, run_retention

STEWARD = "steward@example.com"


def _create_dataset(db_session, tmp_path, *, retention_until=None, status="published"):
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
        status=status,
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
    return ds, (v_raw, raw_file), (v_clean, clean_file)


def _add_requests(db_session, ds, *statuses):
    consumer = db_session.query(User).filter_by(email="consumer@example.com").one()
    reqs = [
        ExchangeRequest(
            dataset_id=ds.id,
            consumer_id=consumer.id,
            purpose="analytics",
            status=s,
        )
        for s in statuses
    ]
    db_session.add_all(reqs)
    db_session.commit()
    return reqs


def _audit(db_session, **filters):
    return db_session.query(AuditLog).filter_by(**filters).all()


def _steward_post(client, token, dataset_id):
    return client.post(
        f"/api/datasets/{dataset_id}/expire",
        headers={"Authorization": f"Bearer {token}"},
    )


# --- Scheduler pass (contract 3, 8) ----------------------------------------


def test_run_retention_expires_past_dataset(db_session, tmp_path):
    ds, (v_raw, raw_file), (v_clean, clean_file) = _create_dataset(
        db_session, tmp_path, retention_until=date.today() - timedelta(days=1)
    )
    pending, approved, downloaded, rejected = _add_requests(
        db_session,
        ds,
        ExchangeRequestStatus.PENDING,
        ExchangeRequestStatus.APPROVED,
        ExchangeRequestStatus.DOWNLOADED,
        ExchangeRequestStatus.REJECTED,
    )

    results = run_retention(db_session)

    [result] = [r for r in results if r.dataset_id == ds.id]
    assert result.success
    assert result.expired_by == "scheduler"
    assert result.deleted_versions == [
        {"version_id": v_raw.id, "kind": "raw"},
        {"version_id": v_clean.id, "kind": "clean"},
    ]
    assert result.expired_requests == [pending.id, approved.id, downloaded.id]

    db_session.expire_all()
    assert not raw_file.exists()
    assert not clean_file.exists()
    assert ds.status == "expired"
    assert ds.expired_at is not None
    assert ds.expired_by == "scheduler"
    for req in (pending, approved, downloaded):
        assert req.status == ExchangeRequestStatus.EXPIRED
    assert rejected.status == ExchangeRequestStatus.REJECTED

    # Metadata (Dataset & DatasetVersion) is preserved
    assert db_session.query(DatasetVersion).filter_by(dataset_id=ds.id).count() == 2

    # Audit objects never expose server paths (contract 5)
    deletes = {
        a.object
        for a in _audit(
            db_session, actor="scheduler", action="DELETE", result="SUCCESS"
        )
    }
    assert f"dataset:{ds.id}:version:{v_raw.id}:raw" in deletes
    assert f"dataset:{ds.id}:version:{v_clean.id}:clean" in deletes
    assert not any(str(tmp_path) in obj for obj in deletes)

    expires = {
        a.object
        for a in _audit(
            db_session, actor="scheduler", action="EXPIRE", result="SUCCESS"
        )
    }
    assert f"dataset:{ds.id}" in expires
    for req in (pending, approved, downloaded):
        assert f"request:{req.id}" in expires
    assert f"request:{rejected.id}" not in expires


def test_run_retention_keeps_dataset_retained_until_today(db_session, tmp_path):
    ds, (_, raw_file), _ = _create_dataset(
        db_session, tmp_path, retention_until=date.today()
    )

    run_retention(db_session, today=date.today())

    db_session.refresh(ds)
    assert ds.status == "published"
    assert raw_file.exists()


def test_run_retention_is_idempotent(db_session, tmp_path):
    ds, _, _ = _create_dataset(
        db_session, tmp_path, retention_until=date.today() - timedelta(days=1)
    )
    run_retention(db_session)
    second = run_retention(db_session)
    assert ds.id not in [r.dataset_id for r in second]


def test_expire_missing_files_ex2(db_session, tmp_path):
    ds, (_, raw_file), (_, clean_file) = _create_dataset(db_session, tmp_path)
    raw_file.unlink()
    clean_file.unlink()
    deletes_before = len(_audit(db_session, action="DELETE"))

    result = expire_dataset(db_session, ds)

    assert result.success is True
    assert result.deleted_versions == []
    db_session.refresh(ds)
    assert ds.status == "expired"
    assert len(_audit(db_session, action="DELETE")) == deletes_before


def test_expire_file_delete_failure_ex1(db_session, tmp_path):
    ds, (v_raw, raw_file), _ = _create_dataset(db_session, tmp_path)
    with patch("app.services.retention.os.remove", side_effect=OSError("perm")):
        result = expire_dataset(db_session, ds)

    assert result.success is False
    db_session.refresh(ds)
    assert ds.status == "published"
    assert ds.expired_at is None
    assert raw_file.exists()
    assert _audit(
        db_session,
        actor="scheduler",
        action="DELETE",
        object=f"dataset:{ds.id}:version:{v_raw.id}:raw",
        result="FAILURE",
    )


def test_run_retention_continues_after_failure(db_session, tmp_path):
    past = date.today() - timedelta(days=1)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    first, _, _ = _create_dataset(db_session, tmp_path / "a", retention_until=past)
    second, _, _ = _create_dataset(db_session, tmp_path / "b", retention_until=past)

    real_remove = retention.os.remove

    def flaky_remove(path):
        if str(tmp_path / "a") in path:
            raise OSError("storage down")
        real_remove(path)

    with patch("app.services.retention.os.remove", side_effect=flaky_remove):
        results = {r.dataset_id: r.success for r in run_retention(db_session)}

    assert results[first.id] is False
    assert results[second.id] is True
    db_session.expire_all()
    assert first.status == "published"
    assert second.status == "expired"


# --- POST /api/datasets/{id}/expire (contract 2) ----------------------------


def test_manual_expire_steward_success(client, db_session, tmp_path, steward_token):
    ds, (v_raw, raw_file), (v_clean, clean_file) = _create_dataset(
        db_session, tmp_path, retention_until=date.today() + timedelta(days=30)
    )
    [req] = _add_requests(db_session, ds, ExchangeRequestStatus.APPROVED)

    res = _steward_post(client, steward_token, ds.id)

    assert res.status_code == 200
    body = res.json()
    assert body["dataset_id"] == ds.id
    assert body["status"] == "expired"
    assert body["expired_by"] == STEWARD
    assert body["expired_at"]
    assert body["deleted_versions"] == [
        {"version_id": v_raw.id, "kind": "raw"},
        {"version_id": v_clean.id, "kind": "clean"},
    ]
    assert body["expired_requests"] == [req.id]
    assert not raw_file.exists()
    assert not clean_file.exists()

    db_session.expire_all()
    assert ds.expired_by == STEWARD
    assert _audit(db_session, actor=STEWARD, action="EXPIRE", object=f"dataset:{ds.id}")


def test_manual_expire_forbidden_for_non_steward(
    client, db_session, tmp_path, consumer_token, provider_token
):
    ds, _, _ = _create_dataset(db_session, tmp_path)
    for token in (consumer_token, provider_token):
        res = _steward_post(client, token, ds.id)
        assert res.status_code == 403
        assert res.json()["detail"] == "Only DataSteward can expire datasets"


def test_manual_expire_not_found_is_audited(client, db_session, steward_token):
    res = _steward_post(client, steward_token, 999999)

    assert res.status_code == 404
    assert res.json()["detail"] == "Dataset not found."
    assert _audit(
        db_session,
        actor=STEWARD,
        action="EXPIRE",
        object="dataset:999999",
        result="FAILURE",
    )


@pytest.mark.parametrize(
    "status,detail",
    [
        ("uploaded", "Only published datasets can be expired"),
        ("expired", "Dataset is already expired"),
    ],
)
def test_manual_expire_conflict(
    client, db_session, tmp_path, steward_token, status, detail
):
    ds, (_, raw_file), _ = _create_dataset(db_session, tmp_path, status=status)

    res = _steward_post(client, steward_token, ds.id)

    assert res.status_code == 409
    assert res.json()["detail"] == detail
    assert raw_file.exists()
    assert _audit(
        db_session,
        actor=STEWARD,
        action="EXPIRE",
        object=f"dataset:{ds.id}",
        result="CONFLICT",
    )


def test_manual_expire_storage_error(client, db_session, tmp_path, steward_token):
    ds, _, _ = _create_dataset(db_session, tmp_path)
    with patch("app.services.retention.os.remove", side_effect=OSError("perm")):
        res = _steward_post(client, steward_token, ds.id)

    assert res.status_code == 500
    assert res.json()["detail"] == "Storage error: dataset files were not deleted"
    db_session.refresh(ds)
    assert ds.status == "published"


def test_dataset_list_exposes_expired_fields(
    client, db_session, tmp_path, steward_token
):
    ds, _, _ = _create_dataset(db_session, tmp_path)
    _steward_post(client, steward_token, ds.id)

    listed = client.get(
        "/api/datasets", headers={"Authorization": f"Bearer {steward_token}"}
    ).json()

    [item] = [d for d in listed if d["id"] == ds.id]
    assert item["status"] == "expired"
    assert item["expired_by"] == STEWARD
    assert item["expired_at"]


# --- Existing endpoints for expired datasets (contract 4) -------------------


def test_download_expired_returns_410(client, db_session, tmp_path, consumer_token):
    ds, _, _ = _create_dataset(db_session, tmp_path)
    [req] = _add_requests(db_session, ds, ExchangeRequestStatus.APPROVED)
    expire_dataset(db_session, ds)

    res = client.get(
        f"/api/requests/{req.id}/download",
        headers={"Authorization": f"Bearer {consumer_token}"},
    )

    assert res.status_code == 410
    assert res.json()["detail"] == (
        "Dataset expired: retention period ended, files were deleted"
    )
    assert _audit(
        db_session,
        actor="consumer@example.com",
        action="DENY",
        object=f"request:{req.id}:expired",
        result="FAILURE",
    )


def test_review_expired_dataset_conflict(client, db_session, tmp_path, provider_token):
    ds, _, _ = _create_dataset(db_session, tmp_path)
    [req] = _add_requests(db_session, ds, ExchangeRequestStatus.PENDING)
    ds.status = "expired"
    db_session.commit()

    for action in ("approve", "reject"):
        res = client.post(
            f"/api/requests/{req.id}/{action}",
            json={"comment": "try"},
            headers={"Authorization": f"Bearer {provider_token}"},
        )
        assert res.status_code == 409
        assert res.json()["detail"].startswith(f"Cannot {action} request")


# --- Scheduler wiring (contract 3) ------------------------------------------


def test_scheduler_disabled_by_env():
    scheduler.start_scheduler()
    assert not scheduler._scheduler.running


def test_scheduler_runs_first_pass_at_startup(monkeypatch):
    monkeypatch.setenv("RETENTION_SCHEDULER_ENABLED", "true")
    monkeypatch.setenv("RETENTION_CHECK_INTERVAL_SECONDS", "120")
    calls = {}

    class FakeScheduler:
        running = False

        def add_job(self, func, **kwargs):
            calls.update(kwargs)

        def start(self):
            calls["started"] = True

    monkeypatch.setattr(scheduler, "_scheduler", FakeScheduler())

    scheduler.start_scheduler()

    assert calls["started"]
    assert calls["seconds"] == 120
    assert calls["next_run_time"] is not None


def test_cli_entry_point_runs_one_pass(monkeypatch):
    monkeypatch.setattr(
        retention, "run_retention_job", lambda: [retention.ExpireResult(1, True)]
    )
    assert retention.main() == 0

    monkeypatch.setattr(
        retention, "run_retention_job", lambda: [retention.ExpireResult(1, False)]
    )
    assert retention.main() == 1
