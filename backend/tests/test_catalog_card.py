"""UC-12 (SCRUM-82): catalog list, catalog card, PATCH metadata.

Contract: docs/api/contract-sprint-4-uc12-uc13.md, sections 6.1-6.3 and 8.
"""

import json
import uuid
from datetime import date, datetime, timedelta

import pytest

from app.models import (
    AnonymizationMethod,
    AnonymizationMethodType,
    AuditLog,
    Dataset,
    DatasetVersion,
    DatasetVersionKind,
    LegalBasis,
    LegalBasisPurpose,
    LegalBasisType,
    User,
)

PROVIDER = "provider@example.com"
COLUMNS = {"employee_id": "object", "full_name": "object", "amount_uah": "float64"}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _dataset(
    db_session,
    *,
    name=None,
    status="published",
    data_class="Personal",
    owner=PROVIDER,
    published_at=None,
):
    ds = Dataset(
        name=name or f"card-{uuid.uuid4().hex[:8]}",
        original_filename="payroll.csv",
        file_path=f"/srv/storage/{uuid.uuid4().hex}.csv",
        file_size=100,
        file_type="csv",
        columns=dict(COLUMNS),
        row_count=500,
        uploaded_by=owner,
        data_class=data_class,
        quality_score=91.8,
        status=status,
        profile_json={"secret": "profile"},
        pii_json=[{"column_name": "full_name", "sample": "Іван"}],
        retention_until=date.today() + timedelta(days=365),
        published_at=published_at or (datetime.now() if status != "uploaded" else None),
    )
    db_session.add(ds)
    db_session.commit()
    db_session.refresh(ds)

    db_session.add_all(
        [
            DatasetVersion(
                dataset_id=ds.id,
                kind=DatasetVersionKind.RAW,
                file_path=ds.file_path,
                sha256="a" * 64,
                row_count=500,
            ),
            DatasetVersion(
                dataset_id=ds.id,
                kind=DatasetVersionKind.CLEAN,
                file_path=f"/srv/storage/clean-{ds.id}.csv",
                sha256="b" * 64,
                row_count=484,
            ),
            AnonymizationMethod(
                dataset_id=ds.id,
                column_name="full_name",
                method=AnonymizationMethodType.MASK,
            ),
        ]
    )
    db_session.commit()
    return ds


def _legal_basis(db_session, ds, *, valid_until=None, revoked=False):
    steward = db_session.query(User).filter_by(email="steward@example.com").one()
    entry = LegalBasis(
        dataset_id=ds.id,
        type=LegalBasisType.CONTRACT,
        document_ref="SECRET-DOC-42",
        date=date.today() - timedelta(days=30),
        purpose=LegalBasisPurpose.REPORTING,
        valid_until=valid_until,
        entered_by=steward.id,
        revoked_at=datetime.now() if revoked else None,
        revoked_reason="secret reason" if revoked else None,
    )
    db_session.add(entry)
    db_session.commit()
    return entry


def _other_provider_token(client, db_session):
    from app.auth import create_access_token, hash_password

    email = f"other-{uuid.uuid4().hex[:8]}@example.com"
    db_session.add(
        User(email=email, hashed_password=hash_password("x"), role="DataProvider")
    )
    db_session.commit()
    return create_access_token({"sub": email})


def _assert_no_secrets(payload, ds):
    text = json.dumps(payload, ensure_ascii=False)
    for secret in (
        "file_path",
        "sha256",
        "/srv/storage",
        "document_ref",
        "SECRET-DOC-42",
        "secret reason",
        "profile_json",
        "pii_json",
        "entered_by",
    ):
        assert secret not in text, secret


# --- GET /api/catalog (6.2) --------------------------------------------------


def test_catalog_lists_only_published_with_new_fields(
    client, db_session, consumer_token
):
    published = _dataset(db_session)
    _legal_basis(db_session, published, valid_until=date.today() + timedelta(days=1))
    draft = _dataset(db_session, status="uploaded")
    expired = _dataset(db_session, status="expired")

    res = client.get("/api/catalog", headers=_auth(consumer_token))

    assert res.status_code == 200
    by_id = {item["id"]: item for item in res.json()}
    assert published.id in by_id
    assert draft.id not in by_id
    assert expired.id not in by_id

    item = by_id[published.id]
    assert item["description"] is None
    assert item["published_at"]
    assert item["retention_until"] == published.retention_until.isoformat()
    assert item["legal_basis_status"] == "active"
    assert item["anonymization_methods"] == [{"column": "full_name", "method": "mask"}]
    _assert_no_secrets(res.json(), published)


def test_catalog_search_and_filter(client, db_session, consumer_token):
    tag = uuid.uuid4().hex[:6]
    match = _dataset(db_session, name=f"Payroll-{tag}", data_class="Personal")
    wrong_class = _dataset(db_session, name=f"payroll-{tag}-x", data_class="Internal")
    wrong_name = _dataset(db_session, name=f"sales-{tag}", data_class="Personal")

    res = client.get(
        "/api/catalog",
        params={"q": f"  PAYROLL-{tag.upper()} ", "data_class": "Personal"},
        headers=_auth(consumer_token),
    )

    ids = {item["id"] for item in res.json()}
    assert match.id in ids
    assert wrong_class.id not in ids
    assert wrong_name.id not in ids


def test_catalog_search_treats_wildcards_literally(client, db_session, consumer_token):
    plain = _dataset(db_session, name=f"abc-{uuid.uuid4().hex[:6]}")
    res = client.get("/api/catalog", params={"q": "%"}, headers=_auth(consumer_token))
    assert plain.id not in {item["id"] for item in res.json()}


@pytest.mark.parametrize("params", [{"q": "x" * 101}, {"data_class": "Secret"}])
def test_catalog_invalid_params_422(client, consumer_token, params):
    res = client.get("/api/catalog", params=params, headers=_auth(consumer_token))
    assert res.status_code == 422


def test_catalog_sorted_by_published_at_desc(client, db_session, consumer_token):
    tag = uuid.uuid4().hex[:6]
    older = _dataset(
        db_session, name=f"sort-{tag}-a", published_at=datetime(2026, 1, 1)
    )
    newer = _dataset(
        db_session, name=f"sort-{tag}-b", published_at=datetime(2026, 6, 1)
    )
    res = client.get(
        "/api/catalog", params={"q": f"sort-{tag}"}, headers=_auth(consumer_token)
    )
    assert [item["id"] for item in res.json()] == [newer.id, older.id]


@pytest.mark.parametrize(
    "bases,expected",
    [
        ([], "none"),
        ([{"revoked": True}], "revoked"),
        ([{"valid_until": date.today() - timedelta(days=1)}], "expired"),
        (
            [{"revoked": True}, {"valid_until": date.today() - timedelta(days=1)}],
            "revoked",
        ),
        ([{"revoked": True}, {}], "active"),
    ],
)
def test_catalog_legal_basis_status(
    client, db_session, consumer_token, bases, expected
):
    ds = _dataset(db_session)
    for kwargs in bases:
        _legal_basis(db_session, ds, **kwargs)

    res = client.get("/api/catalog", headers=_auth(consumer_token))

    [item] = [i for i in res.json() if i["id"] == ds.id]
    assert item["legal_basis_status"] == expected


# --- GET /api/catalog/{id} (6.3) ---------------------------------------------


def test_card_for_consumer_hides_raw_and_secrets(client, db_session, consumer_token):
    ds = _dataset(db_session)
    ds.column_semantics = {"employee_id": "Табельний номер"}
    db_session.commit()
    _legal_basis(db_session, ds, valid_until=date.today() + timedelta(days=10))
    _legal_basis(db_session, ds, revoked=True)

    res = client.get(f"/api/catalog/{ds.id}", headers=_auth(consumer_token))

    assert res.status_code == 200
    card = res.json()
    assert card["status"] == "published"
    assert card["file_type"] == "csv"
    assert card["expired_at"] is None
    assert [v["kind"] for v in card["versions"]] == ["clean"]
    assert card["versions"][0]["row_count"] == 484
    assert card["versions"][0]["methods"] == [{"column": "full_name", "method": "mask"}]
    assert card["columns"] == [
        {
            "name": "employee_id",
            "type": "object",
            "semantics": "Табельний номер",
            "method": None,
        },
        {"name": "full_name", "type": "string", "semantics": None, "method": "mask"},
        {"name": "amount_uah", "type": "float64", "semantics": None, "method": None},
    ]
    # Newest legal basis first, with computed status
    assert [lb["status"] for lb in card["legal_basis"]] == ["revoked", "active"]
    assert set(card["legal_basis"][0]) == {
        "id",
        "type",
        "purpose",
        "date",
        "valid_until",
        "status",
        "revoked_at",
    }
    _assert_no_secrets(card, ds)


@pytest.mark.parametrize("role_token", ["provider_token", "steward_token"])
def test_card_owner_and_steward_see_raw_version(
    client, db_session, request, role_token
):
    ds = _dataset(db_session)
    token = request.getfixturevalue(role_token)

    res = client.get(f"/api/catalog/{ds.id}", headers=_auth(token))

    assert [v["kind"] for v in res.json()["versions"]] == ["raw", "clean"]
    _assert_no_secrets(res.json(), ds)


@pytest.mark.parametrize("status", ["uploaded", "expired"])
def test_card_hidden_from_consumer_and_foreign(
    client, db_session, consumer_token, provider_token, steward_token, status
):
    ds = _dataset(db_session, status=status)
    other_token = _other_provider_token(client, db_session)

    for token in (consumer_token, other_token):
        res = client.get(f"/api/catalog/{ds.id}", headers=_auth(token))
        assert res.status_code == 404
        assert res.json()["detail"] == "Dataset not found."

    for token in (provider_token, steward_token):
        res = client.get(f"/api/catalog/{ds.id}", headers=_auth(token))
        assert res.status_code == 200
        assert res.json()["status"] == status


def test_card_published_visible_to_foreign_provider(client, db_session):
    ds = _dataset(db_session)
    res = client.get(
        f"/api/catalog/{ds.id}",
        headers=_auth(_other_provider_token(client, db_session)),
    )
    assert res.status_code == 200
    assert [v["kind"] for v in res.json()["versions"]] == ["clean"]


def test_card_not_found_is_audited(client, db_session, consumer_token):
    res = client.get("/api/catalog/999999", headers=_auth(consumer_token))

    assert res.status_code == 404
    assert (
        db_session.query(AuditLog)
        .filter_by(
            actor="consumer@example.com",
            action="VIEW_CARD",
            object="dataset:999999",
            result="FAILURE",
        )
        .count()
        >= 1
    )


# --- PATCH /api/datasets/{id}/metadata (6.1) ---------------------------------


def _patch(client, token, dataset_id, body):
    return client.patch(
        f"/api/datasets/{dataset_id}/metadata", json=body, headers=_auth(token)
    )


def test_patch_metadata_owner_success(client, db_session, provider_token):
    ds = _dataset(db_session, status="uploaded")
    body = {
        "description": "  Виплати працівникам за 2026 р.  ",
        "column_semantics": {"employee_id": " Табельний номер "},
    }

    res = _patch(client, provider_token, ds.id, body)

    assert res.status_code == 200
    assert res.json() == {
        "id": ds.id,
        "description": "Виплати працівникам за 2026 р.",
        "column_semantics": {"employee_id": "Табельний номер"},
    }
    assert (
        db_session.query(AuditLog)
        .filter_by(
            action="UPDATE_METADATA", object=f"dataset:{ds.id}", result="SUCCESS"
        )
        .count()
        == 1
    )

    # Shown on the card and in GET /api/datasets
    card = client.get(f"/api/catalog/{ds.id}", headers=_auth(provider_token)).json()
    assert card["description"] == "Виплати працівникам за 2026 р."
    assert card["columns"][0]["semantics"] == "Табельний номер"
    listed = client.get("/api/datasets", headers=_auth(provider_token)).json()
    [item] = [d for d in listed if d["id"] == ds.id]
    assert item["column_semantics"] == {"employee_id": "Табельний номер"}
    assert "expired_at" in item and "expired_by" in item


def test_patch_metadata_partial_and_clear(client, db_session, provider_token):
    ds = _dataset(db_session)
    _patch(
        client,
        provider_token,
        ds.id,
        {"description": "d", "column_semantics": {"full_name": "ПІБ"}},
    )

    # Only description sent -> semantics untouched
    res = _patch(client, provider_token, ds.id, {"description": ""})
    assert res.json()["description"] is None
    assert res.json()["column_semantics"] == {"full_name": "ПІБ"}

    # Full replacement, {} clears
    res = _patch(client, provider_token, ds.id, {"column_semantics": {}})
    assert res.json()["column_semantics"] is None


@pytest.mark.parametrize(
    "body,detail",
    [
        ({"column_semantics": {"xyz": "?"}}, "Unknown column 'xyz'"),
        ({"column_semantics": {"full_name": "   "}}, None),
        ({"column_semantics": {"full_name": "x" * 301}}, None),
        ({"description": "x" * 2001}, None),
    ],
)
def test_patch_metadata_validation_422(
    client, db_session, provider_token, body, detail
):
    ds = _dataset(db_session)
    res = _patch(client, provider_token, ds.id, body)
    assert res.status_code == 422
    if detail:
        assert res.json()["detail"] == detail


def test_patch_metadata_access(client, db_session, consumer_token, steward_token):
    ds = _dataset(db_session)
    for token in (consumer_token, steward_token):
        res = _patch(client, token, ds.id, {"description": "x"})
        assert res.status_code == 403
        assert res.json()["detail"] == (
            "Access forbidden: only the dataset owner can edit metadata"
        )

    res = _patch(client, _other_provider_token(client, db_session), ds.id, {})
    assert res.status_code == 404
    assert res.json()["detail"] == "Dataset not found."


def test_patch_metadata_expired_409(client, db_session, provider_token):
    ds = _dataset(db_session, status="expired")
    res = _patch(client, provider_token, ds.id, {"description": "x"})
    assert res.status_code == 409
    assert res.json()["detail"] == "Dataset is expired"
    assert (
        db_session.query(AuditLog)
        .filter_by(
            action="UPDATE_METADATA", object=f"dataset:{ds.id}", result="CONFLICT"
        )
        .count()
        == 1
    )
