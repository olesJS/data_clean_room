import hashlib
from pathlib import Path

import pytest

from app.models import (
    AnonymizationMethod,
    AuditLog,
    Dataset,
    DatasetVersion,
    DatasetVersionKind,
)
from app.services.anonymizer import (
    apply_anonymization,
    generalize_val,
    hmac_sha256_val,
    mask_val,
)
from app.services.dataset_loader import read_dataset_file

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def test_anonymizer_mask_val():
    assert mask_val("ivan.petrenko@domain.com") == "i***@d***.com"
    assert mask_val("+380501234567") == "+380*****67"
    assert mask_val("2938475610") == "******5610"
    assert mask_val(None) is None
    assert mask_val("") == ""


def test_mask_phone_from_json_keeps_plus_prefix():
    df = read_dataset_file(str(DATA_DIR / "customers.json"), "json")
    cleaned = apply_anonymization(df, {"phone": "mask"})

    assert df["phone"].iloc[0] == "+380919420963"
    assert cleaned["phone"].iloc[0] == "+380*****63"
    # Numbers stay numbers for profiling, generalization and quality rules.
    assert df["customer_id"].dtype == "int64"
    assert df["age"].dtype == "int64"


def test_mask_phone_from_csv_keeps_plus_prefix(tmp_path):
    path = tmp_path / "contacts.csv"
    path.write_text("name;phone\nIvan;+380919420963\n", encoding="utf-8")
    df = read_dataset_file(str(path), "csv")
    cleaned = apply_anonymization(df, {"phone": "mask"})

    assert cleaned["phone"].iloc[0] == "+380*****63"


def test_anonymizer_generalize_val():
    assert generalize_val("34", kind="age") == "30-39"
    assert generalize_val("2024-05-12") == "2024"
    assert generalize_val("12.05.2024") == "2024"
    assert generalize_val("м. Київ, вул. Хрещатик, 1") == "м. Київ"
    assert generalize_val(None) is None


def test_anonymizer_hmac_deterministic():
    val = "user@test.com"
    h1 = hmac_sha256_val(val)
    h2 = hmac_sha256_val(val)
    assert h1 == h2
    assert len(h1) == 64
    assert hmac_sha256_val(None) is None


@pytest.fixture
def payroll_dataset(db_session, tmp_path):
    # Copy payroll into tmp to test clean generation
    src = DATA_DIR / "payroll.csv"
    dest = tmp_path / "payroll.csv"
    dest.write_bytes(src.read_bytes())

    raw_sha = hashlib.sha256(dest.read_bytes()).hexdigest()

    ds = Dataset(
        name="Payroll Test",
        original_filename="payroll.csv",
        file_path=str(dest),
        file_size=dest.stat().st_size,
        file_type="csv",
        columns={"ipn": "object", "amount_uah": "float64"},
        row_count=500,
        uploaded_by="provider@example.com",
    )
    db_session.add(ds)
    db_session.commit()
    db_session.refresh(ds)

    raw_v = DatasetVersion(
        dataset_id=ds.id,
        kind=DatasetVersionKind.RAW,
        file_path=str(dest),
        sha256=raw_sha,
        row_count=500,
    )
    db_session.add(raw_v)
    db_session.commit()

    return ds, raw_sha


def test_preview_anonymize(client, payroll_dataset):
    ds, _ = payroll_dataset
    login = client.post(
        "/api/auth/login",
        json={"email": "provider@example.com", "password": "password123"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    res = client.post(
        f"/api/datasets/{ds.id}/anonymize/preview",
        json={"columns": {"ipn": "mask"}},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert "ipn" in data["columns"]
    assert len(data["columns"]["ipn"]["before"]) <= 10
    assert len(data["columns"]["ipn"]["after"]) <= 10


def test_apply_anonymize_creates_clean_version(client, payroll_dataset, db_session):
    ds, initial_raw_sha = payroll_dataset
    login = client.post(
        "/api/auth/login",
        json={"email": "provider@example.com", "password": "password123"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    res = client.post(
        f"/api/datasets/{ds.id}/anonymize",
        json={"columns": {"ipn": "mask"}},
        headers=headers,
    )
    assert res.status_code == 200

    # Raw file must remain completely unaltered!
    with open(ds.file_path, "rb") as f:
        current_raw_bytes = f.read()
    assert hashlib.sha256(current_raw_bytes).hexdigest() == initial_raw_sha

    # Clean DatasetVersion created
    clean_v = (
        db_session.query(DatasetVersion)
        .filter(
            DatasetVersion.dataset_id == ds.id,
            DatasetVersion.kind == DatasetVersionKind.CLEAN,
        )
        .first()
    )
    assert clean_v is not None
    assert clean_v.row_count == 484  # 16 reject rows dropped
    assert res.json()["rejected_rows"] == 16
    assert len(clean_v.sha256) == 64

    # Check AnonymizationMethod recorded
    meth = (
        db_session.query(AnonymizationMethod)
        .filter(AnonymizationMethod.dataset_id == ds.id)
        .first()
    )
    assert meth is not None
    assert meth.column_name == "ipn"


def test_generalize_unsupported_column_raises_422(client, payroll_dataset):
    """Verify that generalize on non-generalizable column (e.g. ipn) returns 422."""
    ds, _ = payroll_dataset
    p_login = client.post(
        "/api/auth/login",
        json={"email": "provider@example.com", "password": "password123"},
    )
    p_headers = {"Authorization": f"Bearer {p_login.json()['access_token']}"}

    res = client.post(
        f"/api/datasets/{ds.id}/anonymize",
        json={"columns": {"ipn": "generalize"}},
        headers=p_headers,
    )
    assert res.status_code == 422
    assert "Generalization is not supported" in res.json()["detail"]


def test_anonymize_rbac_denials(client, payroll_dataset):
    ds, _ = payroll_dataset

    # Consumer -> 403
    c_login = client.post(
        "/api/auth/login",
        json={"email": "consumer@example.com", "password": "password123"},
    )
    c_headers = {"Authorization": f"Bearer {c_login.json()['access_token']}"}
    assert (
        client.post(
            f"/api/datasets/{ds.id}/anonymize",
            json={"columns": {"ipn": "mask"}},
            headers=c_headers,
        ).status_code
        == 403
    )

    # Unknown dataset -> 404
    p_login = client.post(
        "/api/auth/login",
        json={"email": "provider@example.com", "password": "password123"},
    )
    p_headers = {"Authorization": f"Bearer {p_login.json()['access_token']}"}
    assert (
        client.post(
            "/api/datasets/99999/anonymize",
            json={"columns": {"ipn": "mask"}},
            headers=p_headers,
        ).status_code
        == 404
    )


@pytest.mark.parametrize(
    "name, rejected",
    [("Payroll reject", 1), ("Staff without rules", 0)],
)
def test_reject_rows_are_dropped_only_when_rules_exist(
    client, db_session, tmp_path, name, rejected
):
    path = tmp_path / "data.csv"
    path.write_text(
        "ipn,amount_uah,payment_date\n"
        "1111111111,-5,2026-01-01\n"  # reject: amount_uah <= 0
        ",10,2026-01-01\n",  # flag: empty ipn, the row stays
        encoding="utf-8",
    )
    ds = Dataset(
        name=name,
        original_filename="data.csv",
        file_path=str(path),
        file_size=path.stat().st_size,
        file_type="csv",
        columns={},
        uploaded_by="provider@example.com",
        row_count=2,
    )
    db_session.add(ds)
    db_session.commit()
    login = client.post(
        "/api/auth/login",
        json={"email": "provider@example.com", "password": "password123"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    body = {"columns": {"ipn": "mask"}}
    url = f"/api/datasets/{ds.id}/anonymize"

    preview = client.post(f"{url}/preview", json=body, headers=headers).json()
    applied = client.post(url, json=body, headers=headers).json()

    assert preview["rejected_rows"] == applied["rejected_rows"] == rejected
    assert preview["preview_rows_count"] == applied["row_count"] == 2 - rejected
    audit = db_session.query(AuditLog).filter(
        AuditLog.action == "ANONYMIZE",
        AuditLog.object == f"dataset:{ds.id}:rejected_rows:{rejected}",
    )
    assert audit.count() >= 1
