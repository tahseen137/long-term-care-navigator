from datetime import UTC, date, datetime, timedelta

import pytest

from app.schemas import AppointmentCreate, CareCaseCreate, CareTaskCreate, MedicationCreate, SupportMemberCreate
from app.services import (
    add_appointment,
    add_medication,
    add_support_member,
    add_task,
    create_care_case,
    get_care_case,
    latest_guidance,
    run_case_guidance,
)


def test_create_case_and_generate_guidance(session) -> None:
    care_case = create_care_case(
        session,
        CareCaseCreate(
            title="Garcia Family",
            care_recipient_name="Maria Garcia",
            care_recipient_age=84,
            primary_contact_name="Elena Garcia",
            primary_contact_email="elena@example.com",
            primary_contact_phone="555-2222",
            status="active",
            care_level="moderate",
            living_setting="at_home",
            city="Toronto",
            state_province="ON",
            conditions_summary="Mobility support and diabetes care.",
            goals="Avoid missed medications.",
            notes="",
        ),
    )

    add_support_member(session, care_case, SupportMemberCreate(name="Elena Garcia", relationship="Daughter", support_role="Primary caregiver", email="elena@example.com", phone="555-2222", preferred_contact_method="phone", notes=""))
    add_task(session, care_case, CareTaskCreate(title="Renew prescription", category="medication", priority="high", status="todo", owner_name="Elena", due_at=datetime.now(UTC) + timedelta(days=1), notes=""))
    add_appointment(session, care_case, AppointmentCreate(title="Primary care follow-up", provider_name="Dr. Rao", specialty="Primary Care", scheduled_for=datetime.now(UTC) + timedelta(days=2), location="Clinic", status="scheduled", follow_up_required=False, prep_notes="", follow_up_notes=""))
    add_medication(session, care_case, MedicationCreate(name="Metformin", dosage="500mg", schedule="Twice daily", prescribed_for="Diabetes", pharmacy="Neighbourhood Pharmacy", refill_due_date=date.today() + timedelta(days=7), adherence_risk="medium", notes=""))

    guidance = run_case_guidance(session, care_case)
    refreshed = get_care_case(session, care_case.id)

    assert guidance.executive_summary
    assert latest_guidance(refreshed).id == guidance.id
    assert "## Recommended next actions" in guidance.care_plan_markdown


def test_duplicate_medication_within_case_is_rejected(session) -> None:
    care_case = create_care_case(
        session,
        CareCaseCreate(
            title="Wilson Family",
            care_recipient_name="Ivy Wilson",
            care_recipient_age=71,
            primary_contact_name="Sam Wilson",
            primary_contact_email="sam@example.com",
            primary_contact_phone="555-4444",
            status="active",
            care_level="moderate",
            living_setting="with_family",
            city="Toronto",
            state_province="ON",
            conditions_summary="",
            goals="",
            notes="",
        ),
    )
    payload = MedicationCreate(name="Metformin", dosage="500mg", schedule="Twice daily", prescribed_for="", pharmacy="", refill_due_date=None, adherence_risk="low", notes="")

    add_medication(session, care_case, payload)
    with pytest.raises(ValueError):
        add_medication(session, care_case, payload)
