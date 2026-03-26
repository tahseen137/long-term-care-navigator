from __future__ import annotations

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, selectinload

from app.guidance import generate_guidance_summary
from app.models import Appointment, CareCase, CareTask, GuidanceRun, Medication, SupportMember
from app.reporting import generate_care_plan_markdown
from app.schemas import (
    AppointmentCreate,
    AppointmentUpdate,
    CareCaseCreate,
    CareCaseUpdate,
    CareTaskCreate,
    CareTaskUpdate,
    MedicationCreate,
    MedicationUpdate,
    SupportMemberCreate,
    SupportMemberUpdate,
)


def _care_cases_query() -> Select[tuple[CareCase]]:
    return (
        select(CareCase)
        .options(
            selectinload(CareCase.support_members),
            selectinload(CareCase.tasks),
            selectinload(CareCase.appointments),
            selectinload(CareCase.medications),
            selectinload(CareCase.guidance_runs),
        )
        .order_by(CareCase.updated_at.desc())
    )


def list_care_cases(session: Session) -> list[CareCase]:
    return list(session.scalars(_care_cases_query()))


def create_care_case(session: Session, payload: CareCaseCreate) -> CareCase:
    values = payload.model_dump()
    values["primary_contact_email"] = values.get("primary_contact_email") or ""
    care_case = CareCase(**values)
    session.add(care_case)
    session.commit()
    session.refresh(care_case)
    return care_case


def add_care_cases(session: Session, payloads: list[CareCaseCreate]) -> list[CareCase]:
    created_cases: list[CareCase] = []
    for payload in payloads:
        values = payload.model_dump()
        values["primary_contact_email"] = values.get("primary_contact_email") or ""
        care_case = CareCase(**values)
        session.add(care_case)
        created_cases.append(care_case)
    session.commit()
    for care_case in created_cases:
        session.refresh(care_case)
    return created_cases


def get_care_case(session: Session, care_case_id: str) -> CareCase | None:
    return session.scalars(_care_cases_query().where(CareCase.id == care_case_id)).first()


def update_care_case(session: Session, care_case: CareCase, payload: CareCaseUpdate) -> CareCase:
    updates = payload.model_dump(exclude_unset=True)
    if "primary_contact_email" in updates:
        updates["primary_contact_email"] = updates["primary_contact_email"] or ""
    for key, value in updates.items():
        setattr(care_case, key, value)
    session.add(care_case)
    session.commit()
    session.refresh(care_case)
    return care_case


def delete_care_case(session: Session, care_case: CareCase) -> None:
    session.delete(care_case)
    session.commit()


def _ensure_unique_support_member(care_case: CareCase, name: str, support_role: str, exclude_member_id: str | None = None) -> None:
    target_name = name.strip().casefold()
    target_role = support_role.strip().casefold()
    for member in care_case.support_members:
        if exclude_member_id and member.id == exclude_member_id:
            continue
        if member.name.strip().casefold() == target_name and member.support_role.strip().casefold() == target_role:
            raise ValueError("Support contacts must be unique by name and role within a case")


def add_support_member(session: Session, care_case: CareCase, payload: SupportMemberCreate) -> SupportMember:
    _ensure_unique_support_member(care_case, payload.name, payload.support_role)
    values = payload.model_dump()
    values["email"] = values.get("email") or ""
    member = SupportMember(**values)
    care_case.support_members.append(member)
    session.commit()
    session.refresh(member)
    return member


def get_support_member(care_case: CareCase, member_id: str) -> SupportMember | None:
    return next((member for member in care_case.support_members if member.id == member_id), None)


def update_support_member(session: Session, member: SupportMember, payload: SupportMemberUpdate) -> SupportMember:
    if payload.name is not None or payload.support_role is not None:
        _ensure_unique_support_member(
            member.care_case,
            payload.name or member.name,
            payload.support_role or member.support_role,
            exclude_member_id=member.id,
        )
    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates:
        updates["email"] = updates["email"] or ""
    for key, value in updates.items():
        setattr(member, key, value)
    session.add(member)
    session.commit()
    session.refresh(member)
    return member


def delete_support_member(session: Session, member: SupportMember) -> None:
    session.delete(member)
    session.commit()


def list_tasks(care_case: CareCase) -> list[CareTask]:
    return sorted(care_case.tasks, key=lambda task: (task.status == "done", task.due_at or task.created_at))


def add_task(session: Session, care_case: CareCase, payload: CareTaskCreate) -> CareTask:
    task = CareTask(**payload.model_dump())
    care_case.tasks.append(task)
    session.commit()
    session.refresh(task)
    return task


def get_task(care_case: CareCase, task_id: str) -> CareTask | None:
    return next((task for task in care_case.tasks if task.id == task_id), None)


def update_task(session: Session, task: CareTask, payload: CareTaskUpdate) -> CareTask:
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, key, value)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def delete_task(session: Session, task: CareTask) -> None:
    session.delete(task)
    session.commit()


def list_appointments(care_case: CareCase) -> list[Appointment]:
    return sorted(care_case.appointments, key=lambda appointment: appointment.scheduled_for)


def add_appointment(session: Session, care_case: CareCase, payload: AppointmentCreate) -> Appointment:
    appointment = Appointment(**payload.model_dump())
    care_case.appointments.append(appointment)
    session.commit()
    session.refresh(appointment)
    return appointment


def get_appointment(care_case: CareCase, appointment_id: str) -> Appointment | None:
    return next((item for item in care_case.appointments if item.id == appointment_id), None)


def update_appointment(session: Session, appointment: Appointment, payload: AppointmentUpdate) -> Appointment:
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(appointment, key, value)
    session.add(appointment)
    session.commit()
    session.refresh(appointment)
    return appointment


def delete_appointment(session: Session, appointment: Appointment) -> None:
    session.delete(appointment)
    session.commit()


def _ensure_unique_medication(care_case: CareCase, name: str, dosage: str, exclude_medication_id: str | None = None) -> None:
    target_name = name.strip().casefold()
    target_dosage = dosage.strip().casefold()
    for medication in care_case.medications:
        if exclude_medication_id and medication.id == exclude_medication_id:
            continue
        if medication.name.strip().casefold() == target_name and medication.dosage.strip().casefold() == target_dosage:
            raise ValueError("Medication entries must be unique by name and dosage within a case")


def add_medication(session: Session, care_case: CareCase, payload: MedicationCreate) -> Medication:
    _ensure_unique_medication(care_case, payload.name, payload.dosage)
    medication = Medication(**payload.model_dump())
    care_case.medications.append(medication)
    session.commit()
    session.refresh(medication)
    return medication


def get_medication(care_case: CareCase, medication_id: str) -> Medication | None:
    return next((item for item in care_case.medications if item.id == medication_id), None)


def update_medication(session: Session, medication: Medication, payload: MedicationUpdate) -> Medication:
    if payload.name is not None or payload.dosage is not None:
        _ensure_unique_medication(
            medication.care_case,
            payload.name or medication.name,
            payload.dosage or medication.dosage,
            exclude_medication_id=medication.id,
        )
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(medication, key, value)
    session.add(medication)
    session.commit()
    session.refresh(medication)
    return medication


def delete_medication(session: Session, medication: Medication) -> None:
    session.delete(medication)
    session.commit()


def latest_guidance(care_case: CareCase) -> GuidanceRun | None:
    return care_case.guidance_runs[0] if care_case.guidance_runs else None


def run_case_guidance(session: Session, care_case: CareCase) -> GuidanceRun:
    summary = generate_guidance_summary(care_case)
    markdown = generate_care_plan_markdown(care_case, summary)
    guidance = GuidanceRun(
        care_case_id=care_case.id,
        risk_level=summary.risk_level,
        caregiver_burden_score=summary.score_breakdown.caregiver_burden,
        care_continuity_score=summary.score_breakdown.care_continuity,
        medication_readiness_score=summary.score_breakdown.medication_readiness,
        executive_summary=summary.executive_summary,
        recommended_actions=summary.recommended_actions,
        alert_flags=summary.alert_flags,
        care_plan_markdown=markdown,
    )
    session.add(guidance)
    session.commit()
    session.refresh(guidance)
    return guidance
