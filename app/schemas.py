from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


UserRole = Literal["admin", "navigator", "caregiver", "viewer"]
CareCaseStatus = Literal["active", "on_hold", "closed"]
CareLevel = Literal["low_support", "moderate", "high_touch", "memory_support"]
LivingSetting = Literal["at_home", "with_family", "assisted_living", "skilled_nursing"]
TaskCategory = Literal["care_coordination", "benefits", "medication", "transportation", "home_safety", "legal", "wellbeing"]
TaskPriority = Literal["low", "medium", "high", "urgent"]
TaskStatus = Literal["todo", "in_progress", "blocked", "done"]
AppointmentStatus = Literal["scheduled", "completed", "cancelled", "follow_up_needed"]
AdherenceRisk = Literal["low", "medium", "high"]
PreferredContactMethod = Literal["phone", "text", "email"]
GuidanceRiskLevel = Literal["stable", "watch", "urgent"]


class ScoreBreakdown(BaseModel):
    caregiver_burden: float
    care_continuity: float
    medication_readiness: float


class GuidanceSummary(BaseModel):
    risk_level: GuidanceRiskLevel
    score_breakdown: ScoreBreakdown
    executive_summary: str
    alert_flags: list[str]
    recommended_actions: list[str]
    care_plan_markdown: str


class CareCaseBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=140)
    care_recipient_name: str = Field(..., min_length=2, max_length=120)
    care_recipient_age: int = Field(..., ge=18, le=120)
    primary_contact_name: str = Field(..., min_length=2, max_length=120)
    primary_contact_email: str | None = Field(default=None, max_length=160)
    primary_contact_phone: str = Field(default="", max_length=40)
    status: CareCaseStatus = "active"
    care_level: CareLevel = "moderate"
    living_setting: LivingSetting = "at_home"
    city: str = Field(default="", max_length=80)
    state_province: str = Field(default="", max_length=40)
    conditions_summary: str = Field(default="", max_length=4000)
    goals: str = Field(default="", max_length=4000)
    notes: str = Field(default="", max_length=4000)


class CareCaseCreate(CareCaseBase):
    pass


class CareCaseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=140)
    care_recipient_name: str | None = Field(default=None, min_length=2, max_length=120)
    care_recipient_age: int | None = Field(default=None, ge=18, le=120)
    primary_contact_name: str | None = Field(default=None, min_length=2, max_length=120)
    primary_contact_email: str | None = Field(default=None, max_length=160)
    primary_contact_phone: str | None = Field(default=None, max_length=40)
    status: CareCaseStatus | None = None
    care_level: CareLevel | None = None
    living_setting: LivingSetting | None = None
    city: str | None = Field(default=None, max_length=80)
    state_province: str | None = Field(default=None, max_length=40)
    conditions_summary: str | None = Field(default=None, max_length=4000)
    goals: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=4000)


class SupportMemberBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    relationship: str = Field(default="", max_length=80)
    support_role: str = Field(..., min_length=2, max_length=80)
    email: str | None = Field(default=None, max_length=160)
    phone: str = Field(default="", max_length=40)
    preferred_contact_method: PreferredContactMethod = "phone"
    notes: str = Field(default="", max_length=2000)


class SupportMemberCreate(SupportMemberBase):
    pass


class SupportMemberUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    relationship: str | None = Field(default=None, max_length=80)
    support_role: str | None = Field(default=None, min_length=2, max_length=80)
    email: str | None = Field(default=None, max_length=160)
    phone: str | None = Field(default=None, max_length=40)
    preferred_contact_method: PreferredContactMethod | None = None
    notes: str | None = Field(default=None, max_length=2000)


class SupportMemberRead(SupportMemberBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    care_case_id: str
    created_at: datetime
    updated_at: datetime


class CareTaskBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    category: TaskCategory = "care_coordination"
    priority: TaskPriority = "medium"
    status: TaskStatus = "todo"
    owner_name: str = Field(default="", max_length=120)
    due_at: datetime | None = None
    notes: str = Field(default="", max_length=2000)


class CareTaskCreate(CareTaskBase):
    pass


class CareTaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    category: TaskCategory | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    owner_name: str | None = Field(default=None, max_length=120)
    due_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class CareTaskRead(CareTaskBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    care_case_id: str
    created_at: datetime
    updated_at: datetime


class AppointmentBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    provider_name: str = Field(default="", max_length=120)
    specialty: str = Field(default="", max_length=80)
    scheduled_for: datetime
    location: str = Field(default="", max_length=160)
    status: AppointmentStatus = "scheduled"
    follow_up_required: bool = False
    prep_notes: str = Field(default="", max_length=2000)
    follow_up_notes: str = Field(default="", max_length=2000)


class AppointmentCreate(AppointmentBase):
    pass


class AppointmentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    provider_name: str | None = Field(default=None, max_length=120)
    specialty: str | None = Field(default=None, max_length=80)
    scheduled_for: datetime | None = None
    location: str | None = Field(default=None, max_length=160)
    status: AppointmentStatus | None = None
    follow_up_required: bool | None = None
    prep_notes: str | None = Field(default=None, max_length=2000)
    follow_up_notes: str | None = Field(default=None, max_length=2000)


class AppointmentRead(AppointmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    care_case_id: str
    created_at: datetime
    updated_at: datetime


class MedicationBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    dosage: str = Field(..., min_length=1, max_length=80)
    schedule: str = Field(..., min_length=1, max_length=120)
    prescribed_for: str = Field(default="", max_length=160)
    pharmacy: str = Field(default="", max_length=120)
    refill_due_date: date | None = None
    adherence_risk: AdherenceRisk = "low"
    notes: str = Field(default="", max_length=2000)


class MedicationCreate(MedicationBase):
    pass


class MedicationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    dosage: str | None = Field(default=None, min_length=1, max_length=80)
    schedule: str | None = Field(default=None, min_length=1, max_length=120)
    prescribed_for: str | None = Field(default=None, max_length=160)
    pharmacy: str | None = Field(default=None, max_length=120)
    refill_due_date: date | None = None
    adherence_risk: AdherenceRisk | None = None
    notes: str | None = Field(default=None, max_length=2000)


class MedicationRead(MedicationBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    care_case_id: str
    created_at: datetime
    updated_at: datetime


class GuidanceRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    risk_level: GuidanceRiskLevel
    caregiver_burden_score: float
    care_continuity_score: float
    medication_readiness_score: float
    executive_summary: str
    recommended_actions: list[str]
    alert_flags: list[str]
    care_plan_markdown: str
    created_at: datetime


class CareCaseSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    care_recipient_name: str
    status: str
    care_level: str
    living_setting: str
    city: str
    state_province: str
    created_at: datetime
    updated_at: datetime
    open_task_count: int
    next_appointment_at: datetime | None
    latest_guidance_risk_level: str | None
    latest_guidance_at: datetime | None


class CareCaseRead(CareCaseBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    updated_at: datetime
    support_members: list[SupportMemberRead]
    tasks: list[CareTaskRead]
    appointments: list[AppointmentRead]
    medications: list[MedicationRead]
    guidance_runs: list[GuidanceRunRead]


class SessionLoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9._-]+$")
    password: str = Field(..., min_length=1, max_length=200)
    next_path: str = Field(default="/", max_length=500)


class CurrentUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    full_name: str
    role: UserRole
    is_active: bool
    last_login_at: datetime | None


class UserRead(CurrentUserResponse):
    created_at: datetime
    updated_at: datetime
    failed_login_attempts: int
    locked_until: datetime | None


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9._-]+$")
    full_name: str = Field(default="", max_length=120)
    role: UserRole = "navigator"
    password: str = Field(..., min_length=8, max_length=200)
    is_active: bool = True


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    role: UserRole | None = None
    password: str | None = Field(default=None, min_length=8, max_length=200)
    is_active: bool | None = None


class PermissionSummary(BaseModel):
    can_write: bool
    can_manage_users: bool


class SessionStatusResponse(BaseModel):
    auth_required: bool
    authenticated: bool
    next_path: str | None = None
    csrf_token: str | None = None
    current_user: CurrentUserResponse | None = None
    permissions: PermissionSummary = PermissionSummary(can_write=True, can_manage_users=False)


class CareCaseBulkImportRequest(BaseModel):
    csv_content: str = Field(..., min_length=1, max_length=500_000)


class CareCaseBulkImportResponse(BaseModel):
    created_count: int
    skipped_blank_rows: int
    error_count: int
    errors: list[str]
    care_cases: list[CareCaseRead]


class ActivityEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_user_id: str | None
    actor_username: str
    action: str
    entity_type: str
    entity_id: str | None
    care_case_id: str | None
    description: str
    details: dict[str, object]
    created_at: datetime
