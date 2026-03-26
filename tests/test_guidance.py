from datetime import UTC, date, datetime, timedelta

from app.guidance import generate_guidance_summary
from app.models import Appointment, CareCase, CareTask, Medication, SupportMember


def _case() -> CareCase:
    return CareCase(
        title="Chen Family",
        care_recipient_name="Irene Chen",
        care_recipient_age=81,
        primary_contact_name="Ava Chen",
        primary_contact_email="ava@example.com",
        primary_contact_phone="555-1111",
        status="active",
        care_level="high_touch",
        living_setting="at_home",
        city="Toronto",
        state_province="ON",
        conditions_summary="Fall risk and blood pressure management.",
        goals="Reduce missed medications.",
        notes="",
    )


def test_guidance_summary_flags_risk_and_actions() -> None:
    care_case = _case()
    care_case.tasks = [
        CareTask(title="Book specialist follow-up", category="care_coordination", priority="urgent", status="todo", owner_name="Ava", due_at=datetime.now(UTC) - timedelta(days=1), notes="")
    ]
    care_case.appointments = [
        Appointment(title="Cardiology", provider_name="Dr. Singh", specialty="Cardiology", scheduled_for=datetime.now(UTC) + timedelta(days=3), location="Clinic", status="scheduled", follow_up_required=True, prep_notes="", follow_up_notes="")
    ]
    care_case.medications = [
        Medication(name="Amlodipine", dosage="5mg", schedule="Daily", prescribed_for="BP", pharmacy="Care Rx", refill_due_date=date.today() + timedelta(days=4), adherence_risk="high", notes="")
    ]
    care_case.support_members = []

    summary = generate_guidance_summary(care_case)

    assert summary.risk_level == "urgent"
    assert summary.alert_flags
    assert any("medication" in action.lower() for action in summary.recommended_actions)
    assert summary.score_breakdown.caregiver_burden >= 55


def test_guidance_summary_can_be_stable() -> None:
    care_case = _case()
    care_case.care_level = "low_support"
    care_case.tasks = []
    care_case.appointments = []
    care_case.medications = []
    care_case.support_members = [
        SupportMember(name="Ava Chen", relationship="Daughter", support_role="Family lead", email="", phone="555-1111", preferred_contact_method="phone", notes="")
    ]

    summary = generate_guidance_summary(care_case)

    assert summary.risk_level == "stable"
    assert summary.recommended_actions
