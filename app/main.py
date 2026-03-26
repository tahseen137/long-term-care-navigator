from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from typing import Generator
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.httpsredirect import HTTPSRedirectMiddleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.activity_service import list_activity_events, record_activity
from app.auth import (
    auth_required,
    clear_session,
    csrf_token_matches,
    current_session_user_id,
    ensure_csrf_token,
    is_authenticated,
    login_redirect,
    refresh_session_from_user,
    sanitize_next_path,
    set_authenticated_user_session,
)
from app.care_io import build_case_export, case_template_csv, parse_cases_csv, task_timeline_csv
from app.config import Settings, get_settings
from app.db import DatabaseState, build_database_state, database_is_ready, init_database
from app.models import Appointment, CareCase, CareTask, Medication, SupportMember, User
from app.schemas import (
    ActivityEventRead,
    AppointmentCreate,
    AppointmentRead,
    AppointmentUpdate,
    CareCaseBulkImportRequest,
    CareCaseBulkImportResponse,
    CareCaseCreate,
    CareCaseRead,
    CareCaseSummary,
    CareCaseUpdate,
    CareTaskCreate,
    CareTaskRead,
    CareTaskUpdate,
    CurrentUserResponse,
    GuidanceRunRead,
    MedicationCreate,
    MedicationRead,
    MedicationUpdate,
    PermissionSummary,
    SessionLoginRequest,
    SessionStatusResponse,
    SupportMemberCreate,
    SupportMemberRead,
    SupportMemberUpdate,
    UserCreateRequest,
    UserRead,
    UserUpdateRequest,
)
from app.services import (
    add_appointment,
    add_care_cases,
    add_medication,
    add_support_member,
    add_task,
    create_care_case,
    delete_appointment,
    delete_care_case,
    delete_medication,
    delete_support_member,
    delete_task,
    get_appointment,
    get_care_case,
    get_medication,
    get_support_member,
    get_task,
    latest_guidance,
    list_appointments,
    list_care_cases,
    list_tasks,
    run_case_guidance,
    update_appointment,
    update_care_case,
    update_medication,
    update_support_member,
    update_task,
)
from app.user_service import (
    authenticate_user,
    can_manage_users,
    can_write,
    create_user as create_workspace_user,
    ensure_bootstrap_admin,
    get_user_by_id,
    has_users,
    list_users as list_workspace_users,
    update_user as update_workspace_user,
)


BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _current_user_response(user: User | None) -> CurrentUserResponse | None:
    if user is None:
        return None
    return CurrentUserResponse.model_validate(user)


def _permission_summary(request: Request, user: User | None) -> PermissionSummary:
    if not auth_required(request):
        return PermissionSummary(can_write=True, can_manage_users=True)
    return PermissionSummary(can_write=can_write(user), can_manage_users=can_manage_users(user))


def _session_status(request: Request, user: User | None, next_path: str | None = "/") -> SessionStatusResponse:
    authenticated = is_authenticated(request, user)
    csrf_token = ensure_csrf_token(request) if auth_required(request) and authenticated else None
    return SessionStatusResponse(
        auth_required=auth_required(request),
        authenticated=authenticated,
        next_path=next_path,
        csrf_token=csrf_token,
        current_user=_current_user_response(user),
        permissions=_permission_summary(request, user),
    )


def _care_case_summary(care_case: CareCase) -> CareCaseSummary:
    latest = latest_guidance(care_case)
    open_task_count = sum(1 for task in care_case.tasks if task.status != "done")
    next_appointment = min((appointment.scheduled_for for appointment in care_case.appointments), default=None)
    return CareCaseSummary(
        id=care_case.id,
        title=care_case.title,
        care_recipient_name=care_case.care_recipient_name,
        status=care_case.status,
        care_level=care_case.care_level,
        living_setting=care_case.living_setting,
        city=care_case.city,
        state_province=care_case.state_province,
        created_at=care_case.created_at,
        updated_at=care_case.updated_at,
        open_task_count=open_task_count,
        next_appointment_at=next_appointment,
        latest_guidance_risk_level=latest.risk_level if latest else None,
        latest_guidance_at=latest.created_at if latest else None,
    )


def _care_case_read(care_case: CareCase) -> CareCaseRead:
    return CareCaseRead(
        id=care_case.id,
        title=care_case.title,
        care_recipient_name=care_case.care_recipient_name,
        care_recipient_age=care_case.care_recipient_age,
        primary_contact_name=care_case.primary_contact_name,
        primary_contact_email=care_case.primary_contact_email or None,
        primary_contact_phone=care_case.primary_contact_phone,
        status=care_case.status,
        care_level=care_case.care_level,
        living_setting=care_case.living_setting,
        city=care_case.city,
        state_province=care_case.state_province,
        conditions_summary=care_case.conditions_summary,
        goals=care_case.goals,
        notes=care_case.notes,
        created_at=care_case.created_at,
        updated_at=care_case.updated_at,
        support_members=[SupportMemberRead.model_validate(member) for member in care_case.support_members],
        tasks=[CareTaskRead.model_validate(task) for task in list_tasks(care_case)],
        appointments=[AppointmentRead.model_validate(item) for item in list_appointments(care_case)],
        medications=[MedicationRead.model_validate(item) for item in care_case.medications],
        guidance_runs=[GuidanceRunRead.model_validate(item) for item in care_case.guidance_runs],
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    database_state = build_database_state(resolved_settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_database(database_state, auto_create_schema=resolved_settings.auto_create_schema)
        app.state.settings = resolved_settings
        app.state.database = database_state

        with database_state.session_factory() as session:
            ensure_bootstrap_admin(session, resolved_settings)
            if has_users(session) and not resolved_settings.session_secret:
                raise RuntimeError("session_secret is required when database-backed users exist")
            app.state.auth_required = has_users(session)

        yield
        database_state.engine.dispose()

    app = FastAPI(title=resolved_settings.app_name, version="1.0.0", lifespan=lifespan)

    if resolved_settings.enable_gzip:
        app.add_middleware(GZipMiddleware, minimum_size=500)
    if resolved_settings.session_secret:
        app.add_middleware(
            SessionMiddleware,
            secret_key=resolved_settings.session_secret,
            session_cookie="carepilot_session",
            same_site="lax",
            https_only=resolved_settings.session_https_only,
            max_age=resolved_settings.session_max_age_seconds,
        )
    if resolved_settings.allowed_hosts != ["*"]:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=resolved_settings.allowed_hosts)
    if resolved_settings.enforce_https:
        app.add_middleware(HTTPSRedirectMiddleware)

    @app.middleware("http")
    async def add_response_headers(request: Request, call_next):
        request_id = uuid4().hex
        started_at = perf_counter()
        response = await call_next(request)
        duration_ms = (perf_counter() - started_at) * 1000

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-Ms"] = f"{duration_ms:.2f}"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "form-action 'self'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'"
        )
        if request.url.path in {"/", "/login"}:
            response.headers["Cache-Control"] = "no-store"
        return response

    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

    def get_database_state(request: Request) -> DatabaseState:
        return request.app.state.database  # type: ignore[return-value]

    def get_session(database: DatabaseState = Depends(get_database_state)) -> Generator[Session, None, None]:
        session = database.session_factory()
        try:
            yield session
        finally:
            session.close()

    def get_current_user(request: Request, session: Session = Depends(get_session)) -> User | None:
        if not auth_required(request):
            return None
        user_id = current_session_user_id(request)
        if not user_id:
            return None
        user = get_user_by_id(session, user_id)
        if user is None or not user.is_active:
            clear_session(request)
            return None
        refresh_session_from_user(request, user)
        return user

    def require_api_access(request: Request, current_user: User | None = Depends(get_current_user)) -> User | None:
        if not auth_required(request):
            return None
        if current_user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
        return current_user

    def require_write_access(request: Request, current_user: User | None = Depends(get_current_user)) -> User | None:
        user = require_api_access(request, current_user)
        if user is not None and not can_write(user):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Write access requires caregiver, navigator, or admin role")
        return user

    def require_admin_access(request: Request, current_user: User | None = Depends(get_current_user)) -> User | None:
        user = require_api_access(request, current_user)
        if user is not None and not can_manage_users(user):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
        return user

    def require_csrf_protection(request: Request, current_user: User | None = Depends(get_current_user)) -> None:
        if not auth_required(request) or current_user is None:
            return
        csrf_token = request.headers.get("X-CSRF-Token")
        if not csrf_token_matches(request, csrf_token):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF token missing or invalid")

    def require_care_case(care_case_id: str, session: Session = Depends(get_session)) -> CareCase:
        care_case = get_care_case(session, care_case_id)
        if care_case is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care case not found")
        return care_case

    def require_support_member(member_id: str, care_case: CareCase = Depends(require_care_case)) -> SupportMember:
        member = get_support_member(care_case, member_id)
        if member is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support member not found")
        return member

    def require_task(task_id: str, care_case: CareCase = Depends(require_care_case)) -> CareTask:
        task = get_task(care_case, task_id)
        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        return task

    def require_appointment(appointment_id: str, care_case: CareCase = Depends(require_care_case)) -> Appointment:
        appointment = get_appointment(care_case, appointment_id)
        if appointment is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        return appointment

    def require_medication(medication_id: str, care_case: CareCase = Depends(require_care_case)) -> Medication:
        medication = get_medication(care_case, medication_id)
        if medication is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication not found")
        return medication

    @app.get("/health")
    def healthcheck() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def readiness(database: DatabaseState = Depends(get_database_state)) -> dict[str, str]:
        if not database_is_ready(database):
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database unavailable")
        return {"status": "ready"}

    @app.get("/login", response_class=HTMLResponse)
    def login_page(request: Request, current_user: User | None = Depends(get_current_user)) -> Response:
        if not auth_required(request):
            return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
        if is_authenticated(request, current_user):
            next_path = sanitize_next_path(request.query_params.get("next"))
            return RedirectResponse(url=next_path, status_code=status.HTTP_303_SEE_OTHER)
        template = templates.get_template("login.html")
        return HTMLResponse(template.render(request=request, next_path=sanitize_next_path(request.query_params.get("next"))))

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request, current_user: User | None = Depends(get_current_user)) -> Response:
        if auth_required(request) and not is_authenticated(request, current_user):
            return RedirectResponse(url=login_redirect("/"), status_code=status.HTTP_303_SEE_OTHER)
        template = templates.get_template("index.html")
        return HTMLResponse(
            template.render(
                request=request,
                auth_required=auth_required(request),
                current_user=_current_user_response(current_user),
                permissions=_permission_summary(request, current_user),
                csrf_token=ensure_csrf_token(request) if is_authenticated(request, current_user) else "",
            )
        )

    @app.get("/api/session", response_model=SessionStatusResponse)
    def session_status(request: Request, current_user: User | None = Depends(get_current_user)) -> SessionStatusResponse:
        return _session_status(request, current_user, "/")

    @app.post("/api/session/login", response_model=SessionStatusResponse)
    def login_session(
        payload: SessionLoginRequest,
        request: Request,
        session: Session = Depends(get_session),
    ) -> SessionStatusResponse:
        next_path = sanitize_next_path(payload.next_path)
        if not auth_required(request):
            return _session_status(request, None, next_path)
        result = authenticate_user(session, payload.username, payload.password, request.app.state.settings)
        if result.user is None:
            clear_session(request)
            record_activity(
                session,
                action="auth.login_failed",
                entity_type="session",
                entity_id=None,
                actor_username=payload.username,
                description=f"Failed login attempt for {payload.username}.",
                details={"username": payload.username},
            )
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=result.error or "Invalid credentials")
        set_authenticated_user_session(request, result.user)
        record_activity(
            session,
            action="auth.login",
            entity_type="session",
            entity_id=result.user.id,
            actor_user=result.user,
            description=f"{result.user.username} signed in.",
        )
        return _session_status(request, result.user, next_path)

    @app.post("/api/session/logout", response_model=SessionStatusResponse, dependencies=[Depends(require_api_access), Depends(require_csrf_protection)])
    def logout_session(
        request: Request,
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_api_access),
    ) -> SessionStatusResponse:
        if current_user is not None:
            record_activity(
                session,
                action="auth.logout",
                entity_type="session",
                entity_id=current_user.id,
                actor_user=current_user,
                description=f"{current_user.username} signed out.",
            )
        clear_session(request)
        return SessionStatusResponse(
            auth_required=auth_required(request),
            authenticated=False,
            next_path="/login",
            csrf_token=None,
            current_user=None,
            permissions=PermissionSummary(can_write=False, can_manage_users=False),
        )

    @app.get("/api/activity", response_model=list[ActivityEventRead], dependencies=[Depends(require_api_access)])
    def list_activity_endpoint(session: Session = Depends(get_session)) -> list[ActivityEventRead]:
        return [ActivityEventRead.model_validate(event) for event in list_activity_events(session)]

    @app.get("/api/admin/users", response_model=list[UserRead], dependencies=[Depends(require_admin_access)])
    def list_users_endpoint(session: Session = Depends(get_session)) -> list[UserRead]:
        return [UserRead.model_validate(user) for user in list_workspace_users(session)]

    @app.post("/api/admin/users", response_model=UserRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_admin_access), Depends(require_csrf_protection)])
    def create_user_endpoint(
        payload: UserCreateRequest,
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_admin_access),
    ) -> UserRead:
        try:
            user = create_workspace_user(
                session,
                username=payload.username,
                password=payload.password,
                role=payload.role,
                full_name=payload.full_name,
                is_active=payload.is_active,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        record_activity(
            session,
            action="user.created",
            entity_type="user",
            entity_id=user.id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'admin'} created user {user.username}.",
            details={"role": user.role, "is_active": user.is_active},
        )
        return UserRead.model_validate(user)

    @app.patch("/api/admin/users/{user_id}", response_model=UserRead, dependencies=[Depends(require_admin_access), Depends(require_csrf_protection)])
    def update_user_endpoint(
        user_id: str,
        payload: UserUpdateRequest,
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_admin_access),
    ) -> UserRead:
        user = get_user_by_id(session, user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        try:
            updated = update_workspace_user(
                session,
                user,
                full_name=payload.full_name,
                role=payload.role,
                is_active=payload.is_active,
                password=payload.password,
                acting_user=current_user,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        record_activity(
            session,
            action="user.updated",
            entity_type="user",
            entity_id=updated.id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'admin'} updated user {updated.username}.",
            details={"role": updated.role, "is_active": updated.is_active, "password_reset": payload.password is not None},
        )
        return UserRead.model_validate(updated)

    @app.get("/api/reference/case-template.csv", dependencies=[Depends(require_api_access)])
    def download_case_template() -> PlainTextResponse:
        return PlainTextResponse(
            content=case_template_csv(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="care-case-template.csv"'},
        )

    @app.get("/api/cases", response_model=list[CareCaseSummary], dependencies=[Depends(require_api_access)])
    def list_cases_endpoint(session: Session = Depends(get_session)) -> list[CareCaseSummary]:
        return [_care_case_summary(care_case) for care_case in list_care_cases(session)]

    @app.post("/api/cases", response_model=CareCaseRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def create_case_endpoint(
        payload: CareCaseCreate,
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> CareCaseRead:
        care_case = create_care_case(session, payload)
        care_case = get_care_case(session, care_case.id) or care_case
        record_activity(
            session,
            action="care_case.created",
            entity_type="care_case",
            entity_id=care_case.id,
            care_case_id=care_case.id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} created care case {care_case.title}.",
            details={"status": care_case.status, "care_level": care_case.care_level},
        )
        return _care_case_read(care_case)

    @app.post("/api/cases/import-csv", response_model=CareCaseBulkImportResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def import_cases_endpoint(
        payload: CareCaseBulkImportRequest,
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> CareCaseBulkImportResponse:
        try:
            parsed_cases, errors, skipped_blank_rows = parse_cases_csv(payload.csv_content)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if errors:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"errors": errors, "skipped_blank_rows": skipped_blank_rows},
            )
        if not parsed_cases:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No valid care cases were found in the CSV upload")
        created_cases = add_care_cases(session, parsed_cases)
        record_activity(
            session,
            action="care_case.bulk_imported",
            entity_type="workspace",
            entity_id=None,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} imported {len(created_cases)} care case(s).",
            details={"created_count": len(created_cases), "skipped_blank_rows": skipped_blank_rows},
        )
        return CareCaseBulkImportResponse(
            created_count=len(created_cases),
            skipped_blank_rows=skipped_blank_rows,
            error_count=0,
            errors=[],
            care_cases=[_care_case_read(get_care_case(session, item.id) or item) for item in created_cases],
        )

    @app.get("/api/cases/{care_case_id}", response_model=CareCaseRead, dependencies=[Depends(require_api_access)])
    def get_case_endpoint(care_case: CareCase = Depends(require_care_case)) -> CareCaseRead:
        return _care_case_read(care_case)

    @app.patch("/api/cases/{care_case_id}", response_model=CareCaseRead, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def update_case_endpoint(
        payload: CareCaseUpdate,
        care_case: CareCase = Depends(require_care_case),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> CareCaseRead:
        updated = update_care_case(session, care_case, payload)
        refreshed = get_care_case(session, updated.id) or updated
        record_activity(
            session,
            action="care_case.updated",
            entity_type="care_case",
            entity_id=updated.id,
            care_case_id=updated.id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} updated care case {updated.title}.",
            details=payload.model_dump(exclude_unset=True, mode="json"),
        )
        return _care_case_read(refreshed)

    @app.delete("/api/cases/{care_case_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def delete_case_endpoint(
        care_case: CareCase = Depends(require_care_case),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> Response:
        snapshot = {"care_case_id": care_case.id, "title": care_case.title}
        delete_care_case(session, care_case)
        record_activity(
            session,
            action="care_case.deleted",
            entity_type="care_case",
            entity_id=snapshot["care_case_id"],
            care_case_id=snapshot["care_case_id"],
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} deleted care case {snapshot['title']}.",
            details=snapshot,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post("/api/cases/{care_case_id}/support-members", response_model=SupportMemberRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def add_support_member_endpoint(
        payload: SupportMemberCreate,
        care_case: CareCase = Depends(require_care_case),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> SupportMemberRead:
        try:
            member = add_support_member(session, care_case, payload)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        record_activity(
            session,
            action="support_member.created",
            entity_type="support_member",
            entity_id=member.id,
            care_case_id=care_case.id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} added support member {member.name}.",
            details={"support_role": member.support_role},
        )
        return SupportMemberRead.model_validate(member)

    @app.patch("/api/cases/{care_case_id}/support-members/{member_id}", response_model=SupportMemberRead, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def update_support_member_endpoint(
        payload: SupportMemberUpdate,
        member: SupportMember = Depends(require_support_member),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> SupportMemberRead:
        try:
            updated = update_support_member(session, member, payload)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        record_activity(
            session,
            action="support_member.updated",
            entity_type="support_member",
            entity_id=updated.id,
            care_case_id=updated.care_case_id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} updated support member {updated.name}.",
            details=payload.model_dump(exclude_unset=True, mode="json"),
        )
        return SupportMemberRead.model_validate(updated)

    @app.delete("/api/cases/{care_case_id}/support-members/{member_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def delete_support_member_endpoint(
        member: SupportMember = Depends(require_support_member),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> Response:
        snapshot = {"member_id": member.id, "name": member.name, "care_case_id": member.care_case_id}
        delete_support_member(session, member)
        record_activity(
            session,
            action="support_member.deleted",
            entity_type="support_member",
            entity_id=snapshot["member_id"],
            care_case_id=snapshot["care_case_id"],
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} removed support member {snapshot['name']}.",
            details=snapshot,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post("/api/cases/{care_case_id}/tasks", response_model=CareTaskRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def add_task_endpoint(
        payload: CareTaskCreate,
        care_case: CareCase = Depends(require_care_case),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> CareTaskRead:
        task = add_task(session, care_case, payload)
        record_activity(
            session,
            action="task.created",
            entity_type="care_task",
            entity_id=task.id,
            care_case_id=care_case.id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} added task {task.title}.",
            details={"priority": task.priority, "status": task.status},
        )
        return CareTaskRead.model_validate(task)

    @app.patch("/api/cases/{care_case_id}/tasks/{task_id}", response_model=CareTaskRead, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def update_task_endpoint(
        payload: CareTaskUpdate,
        task: CareTask = Depends(require_task),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> CareTaskRead:
        updated = update_task(session, task, payload)
        record_activity(
            session,
            action="task.updated",
            entity_type="care_task",
            entity_id=updated.id,
            care_case_id=updated.care_case_id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} updated task {updated.title}.",
            details=payload.model_dump(exclude_unset=True, mode="json"),
        )
        return CareTaskRead.model_validate(updated)

    @app.delete("/api/cases/{care_case_id}/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def delete_task_endpoint(
        task: CareTask = Depends(require_task),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> Response:
        snapshot = {"task_id": task.id, "title": task.title, "care_case_id": task.care_case_id}
        delete_task(session, task)
        record_activity(
            session,
            action="task.deleted",
            entity_type="care_task",
            entity_id=snapshot["task_id"],
            care_case_id=snapshot["care_case_id"],
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} deleted task {snapshot['title']}.",
            details=snapshot,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post("/api/cases/{care_case_id}/appointments", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def add_appointment_endpoint(
        payload: AppointmentCreate,
        care_case: CareCase = Depends(require_care_case),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> AppointmentRead:
        appointment = add_appointment(session, care_case, payload)
        record_activity(
            session,
            action="appointment.created",
            entity_type="appointment",
            entity_id=appointment.id,
            care_case_id=care_case.id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} scheduled appointment {appointment.title}.",
            details={"status": appointment.status, "provider_name": appointment.provider_name},
        )
        return AppointmentRead.model_validate(appointment)

    @app.patch("/api/cases/{care_case_id}/appointments/{appointment_id}", response_model=AppointmentRead, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def update_appointment_endpoint(
        payload: AppointmentUpdate,
        appointment: Appointment = Depends(require_appointment),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> AppointmentRead:
        updated = update_appointment(session, appointment, payload)
        record_activity(
            session,
            action="appointment.updated",
            entity_type="appointment",
            entity_id=updated.id,
            care_case_id=updated.care_case_id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} updated appointment {updated.title}.",
            details=payload.model_dump(exclude_unset=True, mode="json"),
        )
        return AppointmentRead.model_validate(updated)

    @app.delete("/api/cases/{care_case_id}/appointments/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def delete_appointment_endpoint(
        appointment: Appointment = Depends(require_appointment),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> Response:
        snapshot = {"appointment_id": appointment.id, "title": appointment.title, "care_case_id": appointment.care_case_id}
        delete_appointment(session, appointment)
        record_activity(
            session,
            action="appointment.deleted",
            entity_type="appointment",
            entity_id=snapshot["appointment_id"],
            care_case_id=snapshot["care_case_id"],
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} deleted appointment {snapshot['title']}.",
            details=snapshot,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post("/api/cases/{care_case_id}/medications", response_model=MedicationRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def add_medication_endpoint(
        payload: MedicationCreate,
        care_case: CareCase = Depends(require_care_case),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> MedicationRead:
        try:
            medication = add_medication(session, care_case, payload)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        record_activity(
            session,
            action="medication.created",
            entity_type="medication",
            entity_id=medication.id,
            care_case_id=care_case.id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} added medication {medication.name}.",
            details={"adherence_risk": medication.adherence_risk},
        )
        return MedicationRead.model_validate(medication)

    @app.patch("/api/cases/{care_case_id}/medications/{medication_id}", response_model=MedicationRead, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def update_medication_endpoint(
        payload: MedicationUpdate,
        medication: Medication = Depends(require_medication),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> MedicationRead:
        try:
            updated = update_medication(session, medication, payload)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        record_activity(
            session,
            action="medication.updated",
            entity_type="medication",
            entity_id=updated.id,
            care_case_id=updated.care_case_id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} updated medication {updated.name}.",
            details=payload.model_dump(exclude_unset=True, mode="json"),
        )
        return MedicationRead.model_validate(updated)

    @app.delete("/api/cases/{care_case_id}/medications/{medication_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def delete_medication_endpoint(
        medication: Medication = Depends(require_medication),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> Response:
        snapshot = {"medication_id": medication.id, "name": medication.name, "care_case_id": medication.care_case_id}
        delete_medication(session, medication)
        record_activity(
            session,
            action="medication.deleted",
            entity_type="medication",
            entity_id=snapshot["medication_id"],
            care_case_id=snapshot["care_case_id"],
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} deleted medication {snapshot['name']}.",
            details=snapshot,
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post("/api/cases/{care_case_id}/guidance", response_model=GuidanceRunRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_write_access), Depends(require_csrf_protection)])
    def run_guidance_endpoint(
        care_case: CareCase = Depends(require_care_case),
        session: Session = Depends(get_session),
        current_user: User | None = Depends(require_write_access),
    ) -> GuidanceRunRead:
        guidance = run_case_guidance(session, care_case)
        record_activity(
            session,
            action="guidance.created",
            entity_type="guidance_run",
            entity_id=guidance.id,
            care_case_id=care_case.id,
            actor_user=current_user,
            description=f"{current_user.username if current_user else 'system'} generated guidance for {care_case.title}.",
            details={"risk_level": guidance.risk_level},
        )
        return GuidanceRunRead.model_validate(guidance)

    @app.get("/api/cases/{care_case_id}/guidance/latest", response_model=GuidanceRunRead, dependencies=[Depends(require_api_access)])
    def latest_guidance_endpoint(care_case: CareCase = Depends(require_care_case)) -> GuidanceRunRead:
        guidance = latest_guidance(care_case)
        if guidance is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No guidance has been generated yet")
        return GuidanceRunRead.model_validate(guidance)

    @app.get("/api/cases/{care_case_id}/export", dependencies=[Depends(require_api_access)])
    def export_case_endpoint(care_case: CareCase = Depends(require_care_case)) -> dict[str, object]:
        return build_case_export(care_case, _care_case_read(care_case))

    @app.get("/api/cases/{care_case_id}/timeline.csv", dependencies=[Depends(require_api_access)])
    def export_case_timeline(care_case: CareCase = Depends(require_care_case)) -> PlainTextResponse:
        guidance = latest_guidance(care_case)
        safe_slug = care_case.title.lower().replace(" ", "-")
        return PlainTextResponse(
            content=task_timeline_csv(care_case, guidance),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}-timeline.csv"'},
        )

    @app.get("/api/cases/{care_case_id}/guidance/latest.md", dependencies=[Depends(require_api_access)])
    def export_latest_guidance_markdown(care_case: CareCase = Depends(require_care_case)) -> PlainTextResponse:
        guidance = latest_guidance(care_case)
        if guidance is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No guidance has been generated yet")
        safe_slug = care_case.title.lower().replace(" ", "-")
        return PlainTextResponse(
            content=guidance.care_plan_markdown,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}-care-plan.md"'},
        )

    return app


app = create_app()
