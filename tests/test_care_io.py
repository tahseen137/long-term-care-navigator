from datetime import UTC, datetime

from app.care_io import build_case_export, case_template_csv, parse_cases_csv, task_timeline_csv
from app.models import CareCase, GuidanceRun
from app.schemas import CareCaseRead


def test_case_template_csv_contains_expected_headers() -> None:
    content = case_template_csv()

    assert "title,care_recipient_name,care_recipient_age" in content
    assert "Lopez Family Care Plan" in content


def test_parse_cases_csv_returns_rows_and_skips_blank_lines() -> None:
    csv_content = case_template_csv() + "\n"

    cases, errors, skipped = parse_cases_csv(csv_content)

    assert len(cases) == 1
    assert errors == []
    assert skipped == 0
    assert cases[0].care_recipient_name == "Isabella Lopez"


def test_parse_cases_csv_validates_headers_and_rows() -> None:
    try:
        parse_cases_csv("title,care_recipient_name\nOnly,Two")
    except ValueError as exc:
        assert "missing required columns" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("Expected a missing-header error")

    _, errors, _ = parse_cases_csv(
        "title,care_recipient_name,care_recipient_age,primary_contact_name,primary_contact_email,primary_contact_phone,status,care_level,living_setting,city,state_province,conditions_summary,goals,notes\n"
        "Bad Case,Name,not-a-number,Contact,,,active,moderate,at_home,Toronto,ON,,,\n"
    )
    assert errors


def test_build_case_export_and_timeline_csv() -> None:
    care_case = CareCase(
        id="case-1",
        title="Lopez Family Care Plan",
        care_recipient_name="Isabella Lopez",
        care_recipient_age=79,
        primary_contact_name="Maya Lopez",
        primary_contact_email="maya@example.com",
        primary_contact_phone="555-0102",
        status="active",
        care_level="moderate",
        living_setting="at_home",
        city="Toronto",
        state_province="ON",
        conditions_summary="Condition summary",
        goals="Goals",
        notes="Notes",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    guidance = GuidanceRun(
        id="guidance-1",
        care_case_id="case-1",
        risk_level="watch",
        caregiver_burden_score=60,
        care_continuity_score=80,
        medication_readiness_score=74,
        executive_summary="Summary",
        recommended_actions=["Action"],
        alert_flags=["Flag"],
        care_plan_markdown="# Plan",
    )
    care_case.guidance_runs = [guidance]

    payload = CareCaseRead(
        id="case-1",
        title="Lopez Family Care Plan",
        care_recipient_name="Isabella Lopez",
        care_recipient_age=79,
        primary_contact_name="Maya Lopez",
        primary_contact_email="maya@example.com",
        primary_contact_phone="555-0102",
        status="active",
        care_level="moderate",
        living_setting="at_home",
        city="Toronto",
        state_province="ON",
        conditions_summary="Condition summary",
        goals="Goals",
        notes="Notes",
        created_at=care_case.created_at,
        updated_at=care_case.updated_at,
        support_members=[],
        tasks=[],
        appointments=[],
        medications=[],
        guidance_runs=[],
    )

    exported = build_case_export(care_case, payload)
    timeline = task_timeline_csv(care_case, guidance)

    assert exported["summary"]["latest_guidance_risk_level"] == "watch"
    assert "Latest guidance" in timeline
