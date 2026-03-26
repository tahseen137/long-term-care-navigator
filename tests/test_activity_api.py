from fastapi.testclient import TestClient


def test_activity_endpoint_returns_case_actions(auth_client: TestClient, auth_headers: dict[str, str]) -> None:
    create_response = auth_client.post(
        "/api/cases",
        headers=auth_headers,
        json={
            "title": "Mendoza Family",
            "care_recipient_name": "Elena Mendoza",
            "care_recipient_age": 82,
            "primary_contact_name": "Rosa Mendoza",
            "primary_contact_email": "rosa@example.com",
            "primary_contact_phone": "555-0100",
            "status": "active",
            "care_level": "moderate",
            "living_setting": "at_home",
            "city": "Toronto",
            "state_province": "ON",
            "conditions_summary": "Heart failure follow-up.",
            "goals": "Keep appointments and medications on track.",
            "notes": "",
        },
    )
    case_id = create_response.json()["id"]

    auth_client.post(
        f"/api/cases/{case_id}/guidance",
        headers=auth_headers,
    )

    response = auth_client.get("/api/activity")

    assert response.status_code == 200
    actions = [item["action"] for item in response.json()]
    assert "care_case.created" in actions
    assert "guidance.created" in actions
