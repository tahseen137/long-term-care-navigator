import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.user_service import create_user


def _login(client: TestClient, username: str = "admin", password: str = "pilot-password"):
    return client.post(
        "/api/session/login",
        json={"username": username, "password": password, "next_path": "/"},
    )


def test_auth_configuration_requires_session_secret_for_bootstrap_admin(tmp_path) -> None:
    with pytest.raises(ValidationError):
        Settings(
            app_env="test",
            database_url=f"sqlite:///{(tmp_path / 'missing-secret.db').resolve()}",
            bootstrap_admin_username="admin",
            bootstrap_admin_password="pilot-password",
        )


def test_workspace_and_api_require_login(auth_client: TestClient) -> None:
    home_response = auth_client.get("/", follow_redirects=False)
    assert home_response.status_code == 303
    assert home_response.headers["location"].startswith("/login")

    api_response = auth_client.get("/api/cases")
    assert api_response.status_code == 401
    assert api_response.json()["detail"] == "Authentication required"

    bad_login_response = _login(auth_client, password="wrong-password")
    assert bad_login_response.status_code == 401
    assert bad_login_response.json()["detail"] == "Invalid credentials"

    login_response = _login(auth_client)
    assert login_response.status_code == 200
    payload = login_response.json()
    assert payload["authenticated"] is True
    assert payload["auth_required"] is True
    assert payload["current_user"]["username"] == "admin"
    assert payload["permissions"]["can_write"] is True
    assert payload["csrf_token"]

    session_response = auth_client.get("/api/session")
    assert session_response.status_code == 200
    assert session_response.json()["authenticated"] is True
    assert session_response.json()["current_user"]["role"] == "admin"

    authorized_response = auth_client.get("/api/cases")
    assert authorized_response.status_code == 200

    logout_response = auth_client.post("/api/session/logout", headers={"X-CSRF-Token": payload["csrf_token"]})
    assert logout_response.status_code == 200
    assert logout_response.json()["authenticated"] is False

    post_logout_response = auth_client.get("/api/cases")
    assert post_logout_response.status_code == 401


def test_login_page_and_security_headers(auth_client: TestClient) -> None:
    response = auth_client.get("/login")

    assert response.status_code == 200
    assert "Username" in response.text
    assert "Password" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"
    assert "content-security-policy" in response.headers


def test_login_page_redirects_after_authentication(auth_client: TestClient) -> None:
    _login(auth_client)

    response = auth_client.get("/login?next=%2Fapi%2Fcases", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/api/cases"


def test_login_behaviour_when_auth_is_disabled(client: TestClient) -> None:
    login_page_response = client.get("/login", follow_redirects=False)
    assert login_page_response.status_code == 303
    assert login_page_response.headers["location"] == "/"

    login_response = client.post(
        "/api/session/login",
        json={"username": "ignored", "password": "ignored", "next_path": "/"},
    )
    assert login_response.status_code == 200
    assert login_response.json()["auth_required"] is False
    assert login_response.json()["authenticated"] is True


def test_csrf_token_required_for_mutating_requests(auth_client: TestClient) -> None:
    login_response = _login(auth_client)
    assert login_response.status_code == 200

    create_without_csrf = auth_client.post(
        "/api/cases",
        json={
            "title": "CSRF Coverage Case",
            "care_recipient_name": "Nina Patel",
            "care_recipient_age": 77,
            "primary_contact_name": "Anya Patel",
            "primary_contact_email": "anya@example.com",
            "primary_contact_phone": "555-0199",
            "status": "active",
            "care_level": "moderate",
            "living_setting": "at_home",
            "city": "Toronto",
            "state_province": "ON",
            "conditions_summary": "",
            "goals": "",
            "notes": "",
        },
    )
    assert create_without_csrf.status_code == 403
    assert create_without_csrf.json()["detail"] == "CSRF token missing or invalid"


def test_viewer_cannot_write(auth_client: TestClient) -> None:
    with auth_client.app.state.database.session_factory() as session:
        create_user(
            session,
            username="viewer.user",
            password="viewer-password",
            role="viewer",
            full_name="Viewer User",
        )

    viewer_login = _login(auth_client, username="viewer.user", password="viewer-password")
    assert viewer_login.status_code == 200
    csrf_token = viewer_login.json()["csrf_token"]

    create_response = auth_client.post(
        "/api/cases",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "title": "Viewer Restricted Case",
            "care_recipient_name": "Jordan Lee",
            "care_recipient_age": 74,
            "primary_contact_name": "Mia Lee",
            "primary_contact_email": "mia@example.com",
            "primary_contact_phone": "555-0177",
            "status": "active",
            "care_level": "moderate",
            "living_setting": "with_family",
            "city": "Toronto",
            "state_province": "ON",
            "conditions_summary": "",
            "goals": "",
            "notes": "",
        },
    )
    assert create_response.status_code == 403
    assert create_response.json()["detail"] == "Write access requires caregiver, navigator, or admin role"


def test_login_lockout_after_repeated_failures(auth_client: TestClient) -> None:
    for _ in range(5):
        response = _login(auth_client, password="wrong-password")
        assert response.status_code == 401

    locked_response = _login(auth_client)
    assert locked_response.status_code == 401
    assert locked_response.json()["detail"] == "Account temporarily locked. Try again later."


def test_inactive_user_session_is_cleared(auth_client: TestClient) -> None:
    with auth_client.app.state.database.session_factory() as session:
        user = create_user(
            session,
            username="caregiver.user",
            password="caregiver-password",
            role="caregiver",
            full_name="Caregiver User",
        )

    login_response = _login(auth_client, username="caregiver.user", password="caregiver-password")
    assert login_response.status_code == 200

    with auth_client.app.state.database.session_factory() as session:
        stored_user = session.get(type(user), user.id)
        stored_user.is_active = False
        session.add(stored_user)
        session.commit()

    session_response = auth_client.get("/api/session")
    assert session_response.status_code == 200
    assert session_response.json()["authenticated"] is False
