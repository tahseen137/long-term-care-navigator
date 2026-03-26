from fastapi.testclient import TestClient


def test_index_page_renders_workspace_copy(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "AI Long-Term Care Navigator" in response.text
    assert "Care coordination workspace" in response.text


def test_login_page_renders_for_protected_workspace(auth_client: TestClient) -> None:
    response = auth_client.get("/login")

    assert response.status_code == 200
    assert "Sign in to the care workspace" in response.text
