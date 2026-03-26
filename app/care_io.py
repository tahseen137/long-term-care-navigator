from __future__ import annotations

import csv
import io

from app.models import CareCase, GuidanceRun
from app.schemas import CareCaseCreate, CareCaseRead


CASE_TEMPLATE_HEADERS = [
    "title",
    "care_recipient_name",
    "care_recipient_age",
    "primary_contact_name",
    "primary_contact_email",
    "primary_contact_phone",
    "status",
    "care_level",
    "living_setting",
    "city",
    "state_province",
    "conditions_summary",
    "goals",
    "notes",
]


def case_template_csv() -> str:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=CASE_TEMPLATE_HEADERS, lineterminator="\n")
    writer.writeheader()
    writer.writerow(
        {
            "title": "Lopez Family Care Plan",
            "care_recipient_name": "Isabella Lopez",
            "care_recipient_age": "79",
            "primary_contact_name": "Maya Lopez",
            "primary_contact_email": "maya@example.com",
            "primary_contact_phone": "555-0102",
            "status": "active",
            "care_level": "moderate",
            "living_setting": "at_home",
            "city": "Toronto",
            "state_province": "ON",
            "conditions_summary": "Hypertension, mobility support after fall.",
            "goals": "Keep appointments organized and reduce missed medications.",
            "notes": "Prefers morning calls and written follow-up notes.",
        }
    )
    return output.getvalue()


def parse_cases_csv(csv_content: str) -> tuple[list[CareCaseCreate], list[str], int]:
    if not csv_content.strip():
        raise ValueError("CSV content is empty")

    reader = csv.DictReader(io.StringIO(csv_content))
    if reader.fieldnames is None:
        raise ValueError("CSV header row is missing")

    missing_headers = [header for header in CASE_TEMPLATE_HEADERS if header not in reader.fieldnames]
    if missing_headers:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing_headers)}")

    parsed_cases: list[CareCaseCreate] = []
    errors: list[str] = []
    skipped_blank_rows = 0

    for row_number, row in enumerate(reader, start=2):
        if not any((value or "").strip() for value in row.values()):
            skipped_blank_rows += 1
            continue

        try:
            parsed_cases.append(
                CareCaseCreate(
                    title=(row.get("title") or "").strip(),
                    care_recipient_name=(row.get("care_recipient_name") or "").strip(),
                    care_recipient_age=int((row.get("care_recipient_age") or "0").strip()),
                    primary_contact_name=(row.get("primary_contact_name") or "").strip(),
                    primary_contact_email=((row.get("primary_contact_email") or "").strip() or None),
                    primary_contact_phone=(row.get("primary_contact_phone") or "").strip(),
                    status=(row.get("status") or "active").strip() or "active",
                    care_level=(row.get("care_level") or "moderate").strip() or "moderate",
                    living_setting=(row.get("living_setting") or "at_home").strip() or "at_home",
                    city=(row.get("city") or "").strip(),
                    state_province=(row.get("state_province") or "").strip(),
                    conditions_summary=(row.get("conditions_summary") or "").strip(),
                    goals=(row.get("goals") or "").strip(),
                    notes=(row.get("notes") or "").strip(),
                )
            )
        except Exception as exc:  # pragma: no cover - exercised via integration response
            errors.append(f"Row {row_number}: {exc}")

    return parsed_cases, errors, skipped_blank_rows


def build_case_export(care_case: CareCase, payload: CareCaseRead) -> dict[str, object]:
    latest_guidance = care_case.guidance_runs[0] if care_case.guidance_runs else None
    return {
        "care_case": payload.model_dump(mode="json"),
        "summary": {
            "title": care_case.title,
            "care_recipient_name": care_case.care_recipient_name,
            "status": care_case.status,
            "care_level": care_case.care_level,
            "living_setting": care_case.living_setting,
            "latest_guidance_risk_level": latest_guidance.risk_level if latest_guidance else None,
        },
    }


def task_timeline_csv(care_case: CareCase, guidance: GuidanceRun | None) -> str:
    output = io.StringIO()
    fieldnames = ["kind", "title", "status", "owner_or_provider", "when", "notes"]
    writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()

    for task in care_case.tasks:
        writer.writerow(
            {
                "kind": "task",
                "title": task.title,
                "status": task.status,
                "owner_or_provider": task.owner_name,
                "when": task.due_at.isoformat() if task.due_at else "",
                "notes": task.notes,
            }
        )

    for appointment in care_case.appointments:
        writer.writerow(
            {
                "kind": "appointment",
                "title": appointment.title,
                "status": appointment.status,
                "owner_or_provider": appointment.provider_name,
                "when": appointment.scheduled_for.isoformat(),
                "notes": appointment.follow_up_notes or appointment.prep_notes,
            }
        )

    if guidance:
        writer.writerow(
            {
                "kind": "guidance",
                "title": "Latest guidance",
                "status": guidance.risk_level,
                "owner_or_provider": "",
                "when": guidance.created_at.isoformat() if guidance.created_at else "",
                "notes": guidance.executive_summary,
            }
        )

    return output.getvalue()
