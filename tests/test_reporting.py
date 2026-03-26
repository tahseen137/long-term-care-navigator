from app.models import CareCase
from app.reporting import generate_care_plan_markdown
from app.schemas import GuidanceSummary, ScoreBreakdown


def test_generate_care_plan_markdown_contains_sections() -> None:
    care_case = CareCase(
        title="Ng Family",
        care_recipient_name="Helen Ng",
        care_recipient_age=76,
        primary_contact_name="Daniel Ng",
        primary_contact_email="daniel@example.com",
        primary_contact_phone="555-7777",
        status="active",
        care_level="moderate",
        living_setting="with_family",
        city="Toronto",
        state_province="ON",
        conditions_summary="Post-surgery recovery.",
        goals="Keep wound checks and medications organized.",
        notes="Needs transportation help.",
    )
    guidance = GuidanceSummary(
        risk_level="watch",
        score_breakdown=ScoreBreakdown(caregiver_burden=58, care_continuity=81, medication_readiness=76),
        executive_summary="A moderate support load is emerging.",
        alert_flags=["Two tasks are overdue."],
        recommended_actions=["Confirm transport for the next visit."],
        care_plan_markdown="",
    )

    markdown = generate_care_plan_markdown(care_case, guidance)

    assert "# Ng Family" in markdown
    assert "## Support team" in markdown
    assert "## Recommended next actions" in markdown
    assert "Confirm transport for the next visit." in markdown
