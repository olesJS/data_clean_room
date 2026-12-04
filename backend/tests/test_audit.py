import pytest

from app.audit import log_event
from app.models import AuditLog, Dataset, ExchangeRequest


def test_log_event_direct(db_session):
    entry = log_event(
        actor="system_admin@example.com",
        action="TEST_ACTION",
        object="test_resource",
        result="SUCCESS",
        db=db_session,
    )
    assert entry is not None
    assert entry.id is not None
    assert entry.actor == "system_admin@example.com"
    assert entry.action == "TEST_ACTION"
    assert entry.object == "test_resource"
    assert entry.result == "SUCCESS"

    found = db_session.query(AuditLog).filter_by(id=entry.id).first()
    assert found is not None
    assert found.actor == "system_admin@example.com"


def test_login_creates_audit_record(client, db_session):
    # Failed login attempt
    client.post(
        "/api/auth/login",
        json={"email": "provider@example.com", "password": "wrong_pwd"},
    )
    failed_log = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.actor == "provider@example.com",
            AuditLog.action == "LOGIN",
            AuditLog.result == "FAILURE",
        )
        .first()
    )
    assert failed_log is not None

    # Successful login attempt
    client.post(
        "/api/auth/login",
        json={"email": "provider@example.com", "password": "password123"},
    )
    success_log = (
        db_session.query(AuditLog)
        .filter(AuditLog.actor == "provider@example.com", AuditLog.result == "SUCCESS")
        .first()
    )
    assert success_log is not None
    assert success_log.action == "LOGIN"


def test_get_audit_as_data_steward(client):
    # Login as DataSteward
    steward_res = client.post(
        "/api/auth/login",
        json={"email": "steward@example.com", "password": "password123"},
    )
    token = steward_res.json()["access_token"]

    response = client.get(
        "/audit",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    logs = response.json()
    assert isinstance(logs, list)
    assert len(logs) > 0
    # Every item contains required fields
    first = logs[0]
    assert "actor" in first
    assert "action" in first
    assert "object" in first
    assert "result" in first


def test_get_audit_forbidden_for_other_roles(client, db_session):
    # Login as DataProvider
    provider_res = client.post(
        "/api/auth/login",
        json={"email": "provider@example.com", "password": "password123"},
    )
    token = provider_res.json()["access_token"]

    response = client.get(
        "/audit",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert "DataSteward" in response.json()["detail"]

    forbidden_log = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.actor == "provider@example.com",
            AuditLog.result == "FORBIDDEN",
        )
        .first()
    )
    assert forbidden_log is not None
    assert forbidden_log.action == "ACCESS_DENIED"


def test_get_audit_unauthenticated(client, db_session):
    response = client.get("/audit")
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}

    unauth_log = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.actor == "unauthenticated",
            AuditLog.result == "UNAUTHORIZED",
        )
        .first()
    )
    assert unauth_log is not None


def test_audit_filter_by_dataset(client, db_session, steward_token):
    """UC-11, AC2: only this dataset and its requests, oldest first."""

    def add_dataset(dataset_id):
        db_session.add(
            Dataset(
                id=dataset_id,
                name=f"audit-{dataset_id}",
                original_filename="a.csv",
                file_path="a.csv",
                file_size=1,
                file_type="csv",
                columns={"a": "int64"},
                row_count=1,
                uploaded_by="provider@example.com",
            )
        )

    def add_request(request_id, dataset_id):
        db_session.add(
            ExchangeRequest(
                id=request_id,
                dataset_id=dataset_id,
                consumer_id=1,
                purpose="analytics",
            )
        )

    # Ids chosen so that one is a string prefix of the other
    add_dataset(7001)
    add_dataset(70012)
    add_request(8001, 7001)
    add_request(80012, 70012)
    db_session.commit()

    own = ["dataset:7001:name", "dataset:7001", "request:8001", "request:8001:expired"]
    other = ["dataset:70012", "dataset:70012:clean", "request:80012", "/audit"]
    for obj in own + other + ["dataset:424242"]:
        log_event("a@example.com", "TEST_FILTER", obj, "SUCCESS", db=db_session)

    headers = {"Authorization": f"Bearer {steward_token}"}
    for path in ("/api/audit", "/audit"):
        res = client.get(f"{path}?dataset_id=7001", headers=headers)
        assert res.status_code == 200
        assert [e["object"] for e in res.json()] == own

    # Missing dataset: empty list, not 404
    res = client.get("/api/audit?dataset_id=424242", headers=headers)
    assert res.status_code == 200
    assert res.json() == []


@pytest.mark.parametrize("token_fixture", ["provider_token", "consumer_token"])
def test_audit_filter_forbidden_for_other_roles(
    client, db_session, request, token_fixture
):
    token = request.getfixturevalue(token_fixture)
    before = db_session.query(AuditLog).filter_by(action="ACCESS_DENIED").count()

    res = client.get(
        "/api/audit?dataset_id=1", headers={"Authorization": f"Bearer {token}"}
    )

    assert res.status_code == 403
    db_session.expire_all()
    after = db_session.query(AuditLog).filter_by(action="ACCESS_DENIED").count()
    assert after == before + 1
