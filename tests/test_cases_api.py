from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient


def _create_case(auth_client: TestClient, auth_headers: dict[str, str]) -> dict[str, object]:
    response = auth_client.post(
        "/api/cases",
        headers=auth_headers,
        json={
            "title": "Campbell Family",
            "care_recipient_name": "Lena Campbell",
            "care_recipient_age": 78,
            "primary_contact_name": "Mira Campbell",
            "primary_contact_email": "mira@example.com",
            "primary_contact_phone": "555-3333",
            "status": "active",
            "care_level": "moderate",
            "living_setting": "at_home",
            "city": "Toronto",
            "state_province": "ON",
            "conditions_summary": "Cardiology follow-up and medication management.",
            "goals": "Keep follow-ups and prescriptions on time.",
            "notes": "Prefers texts for reminders.",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_case_crud_guidance_and_exports(auth_client: TestClient, auth_headers: dict[str, str]) -> None:
    case_payload = _create_case(auth_client, auth_headers)
    case_id = case_payload["id"]

    support_response = auth_client.post(
        f"/api/cases/{case_id}/support-members",
        headers=auth_headers,
        json={
            "name": "Mira Campbell",
            "relationship": "Daughter",
            "support_role": "Primary caregiver",
            "email": "mira@example.com",
            "phone": "555-3333",
            "preferred_contact_method": "text",
            "notes": "",
        },
    )
    assert support_response.status_code == 201

    task_response = auth_client.post(
        f"/api/cases/{case_id}/tasks",
        headers=auth_headers,
        json={
            "title": "Arrange transport",
            "category": "transportation",
            "priority": "high",
            "status": "todo",
            "owner_name": "Mira",
            "due_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "notes": "",
        },
    )
    assert task_response.status_code == 201

    appointment_response = auth_client.post(
        f"/api/cases/{case_id}/appointments",
        headers=auth_headers,
        json={
            "title": "Cardiology",
            "provider_name": "Dr. Evans",
            "specialty": "Cardiology",
            "scheduled_for": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
            "location": "Downtown Clinic",
            "status": "scheduled",
            "follow_up_required": False,
            "prep_notes": "Bring medication list.",
            "follow_up_notes": "",
        },
    )
    assert appointment_response.status_code == 201

    medication_response = auth_client.post(
        f"/api/cases/{case_id}/medications",
        headers=auth_headers,
        json={
            "name": "Atorvastatin",
            "dosage": "10mg",
            "schedule": "Nightly",
            "prescribed_for": "Cholesterol",
            "pharmacy": "Main Street Pharmacy",
            "refill_due_date": (date.today() + timedelta(days=5)).isoformat(),
            "adherence_risk": "medium",
            "notes": "",
        },
    )
    assert medication_response.status_code == 201

    guidance_response = auth_client.post(f"/api/cases/{case_id}/guidance", headers=auth_headers)
    assert guidance_response.status_code == 201
    assert guidance_response.json()["risk_level"] in {"stable", "watch", "urgent"}

    detail_response = auth_client.get(f"/api/cases/{case_id}")
    assert detail_response.status_code == 200
    detail_payload = detail_response.json()
    assert len(detail_payload["support_members"]) == 1
    assert len(detail_payload["tasks"]) == 1
    assert len(detail_payload["appointments"]) == 1
    assert len(detail_payload["medications"]) == 1
    assert len(detail_payload["guidance_runs"]) == 1

    list_response = auth_client.get("/api/cases")
    assert list_response.status_code == 200
    assert list_response.json()[0]["title"] == "Campbell Family"

    export_response = auth_client.get(f"/api/cases/{case_id}/export")
    assert export_response.status_code == 200
    assert export_response.json()["summary"]["title"] == "Campbell Family"

    timeline_response = auth_client.get(f"/api/cases/{case_id}/timeline.csv")
    assert timeline_response.status_code == 200
    assert "Arrange transport" in timeline_response.text

    markdown_response = auth_client.get(f"/api/cases/{case_id}/guidance/latest.md")
    assert markdown_response.status_code == 200
    assert "## Recommended next actions" in markdown_response.text


def test_case_csv_import(auth_client: TestClient, auth_headers: dict[str, str]) -> None:
    csv_content = (
        "title,care_recipient_name,care_recipient_age,primary_contact_name,primary_contact_email,primary_contact_phone,status,care_level,living_setting,city,state_province,conditions_summary,goals,notes\n"
        "Howard Family,Anne Howard,80,Sofia Howard,sofia@example.com,555-1212,active,moderate,at_home,Toronto,ON,Arthritis support,Keep follow-ups organized,Bring walker to visits\n"
    )

    response = auth_client.post(
        "/api/cases/import-csv",
        headers=auth_headers,
        json={"csv_content": csv_content},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["created_count"] == 1
    assert payload["care_cases"][0]["title"] == "Howard Family"


def test_case_update_child_updates_deletes_and_missing_routes(auth_client: TestClient, auth_headers: dict[str, str]) -> None:
    template_response = auth_client.get("/api/reference/case-template.csv")
    assert template_response.status_code == 200
    assert "care_recipient_name" in template_response.text

    case_payload = _create_case(auth_client, auth_headers)
    case_id = case_payload["id"]

    update_case = auth_client.patch(
        f"/api/cases/{case_id}",
        headers=auth_headers,
        json={"city": "Ottawa", "notes": "Updated notes"},
    )
    assert update_case.status_code == 200
    assert update_case.json()["city"] == "Ottawa"

    support_id = auth_client.post(
        f"/api/cases/{case_id}/support-members",
        headers=auth_headers,
        json={
            "name": "Mira Campbell",
            "relationship": "Daughter",
            "support_role": "Primary caregiver",
            "email": "mira@example.com",
            "phone": "555-3333",
            "preferred_contact_method": "text",
            "notes": "",
        },
    ).json()["id"]
    task_id = auth_client.post(
        f"/api/cases/{case_id}/tasks",
        headers=auth_headers,
        json={
            "title": "Review insurance forms",
            "category": "benefits",
            "priority": "medium",
            "status": "todo",
            "owner_name": "Mira",
            "due_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
            "notes": "",
        },
    ).json()["id"]
    appointment_id = auth_client.post(
        f"/api/cases/{case_id}/appointments",
        headers=auth_headers,
        json={
            "title": "Physio",
            "provider_name": "Dr. Lane",
            "specialty": "Physiotherapy",
            "scheduled_for": (datetime.now(UTC) + timedelta(days=4)).isoformat(),
            "location": "Clinic",
            "status": "scheduled",
            "follow_up_required": False,
            "prep_notes": "",
            "follow_up_notes": "",
        },
    ).json()["id"]
    medication_id = auth_client.post(
        f"/api/cases/{case_id}/medications",
        headers=auth_headers,
        json={
            "name": "Vitamin D",
            "dosage": "1000 IU",
            "schedule": "Daily",
            "prescribed_for": "Supplement",
            "pharmacy": "Care Pharmacy",
            "refill_due_date": (date.today() + timedelta(days=20)).isoformat(),
            "adherence_risk": "low",
            "notes": "",
        },
    ).json()["id"]

    assert auth_client.get(f"/api/cases/{case_id}/guidance/latest").status_code == 404
    assert auth_client.get("/api/cases/missing-case").status_code == 404
    assert auth_client.patch(f"/api/cases/{case_id}/support-members/missing", headers=auth_headers, json={"notes": "x"}).status_code == 404
    assert auth_client.patch(f"/api/cases/{case_id}/tasks/missing", headers=auth_headers, json={"status": "done"}).status_code == 404
    assert auth_client.patch(f"/api/cases/{case_id}/appointments/missing", headers=auth_headers, json={"status": "cancelled"}).status_code == 404
    assert auth_client.patch(f"/api/cases/{case_id}/medications/missing", headers=auth_headers, json={"notes": "x"}).status_code == 404

    support_update = auth_client.patch(
        f"/api/cases/{case_id}/support-members/{support_id}",
        headers=auth_headers,
        json={"notes": "Primary decision maker"},
    )
    assert support_update.status_code == 200

    task_update = auth_client.patch(
        f"/api/cases/{case_id}/tasks/{task_id}",
        headers=auth_headers,
        json={"status": "done"},
    )
    assert task_update.status_code == 200

    appointment_update = auth_client.patch(
        f"/api/cases/{case_id}/appointments/{appointment_id}",
        headers=auth_headers,
        json={"status": "completed", "follow_up_notes": "Review exercise plan"},
    )
    assert appointment_update.status_code == 200

    medication_update = auth_client.patch(
        f"/api/cases/{case_id}/medications/{medication_id}",
        headers=auth_headers,
        json={"notes": "Take with breakfast"},
    )
    assert medication_update.status_code == 200

    guidance_response = auth_client.post(f"/api/cases/{case_id}/guidance", headers=auth_headers)
    assert guidance_response.status_code == 201
    latest_guidance = auth_client.get(f"/api/cases/{case_id}/guidance/latest")
    assert latest_guidance.status_code == 200

    assert auth_client.delete(f"/api/cases/{case_id}/support-members/{support_id}", headers=auth_headers).status_code == 204
    assert auth_client.delete(f"/api/cases/{case_id}/tasks/{task_id}", headers=auth_headers).status_code == 204
    assert auth_client.delete(f"/api/cases/{case_id}/appointments/{appointment_id}", headers=auth_headers).status_code == 204
    assert auth_client.delete(f"/api/cases/{case_id}/medications/{medication_id}", headers=auth_headers).status_code == 204
    assert auth_client.delete(f"/api/cases/{case_id}", headers=auth_headers).status_code == 204
