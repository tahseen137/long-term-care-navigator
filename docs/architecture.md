# Architecture

## Product shape

AI Long-Term Care Navigator is a single-workspace web application for managing ongoing care coordination. The product is optimized for navigator teams and families that need one place to keep case context, tasks, appointments, medications, and support contacts aligned.

## Core modules

- `app/main.py`: FastAPI application, session/auth flows, and HTTP routes
- `app/models.py`: SQLAlchemy models for users, activity events, care cases, support members, tasks, appointments, medications, and guidance runs
- `app/services.py`: CRUD and orchestration layer for case operations
- `app/guidance.py`: rules-based care guidance scoring engine
- `app/reporting.py`: care-plan markdown generation
- `app/care_io.py`: CSV template, CSV parsing, and export helpers
- `app/user_service.py`: authentication and role-management logic
- `app/activity_service.py`: persistent audit trail

## Data model

### Top-level aggregate

- `CareCase`
  - recipient identity and age
  - primary caregiver/contact details
  - care level, living setting, status
  - goals, condition summary, notes

### Child records

- `SupportMember`
- `CareTask`
- `Appointment`
- `Medication`
- `GuidanceRun`

### Workspace records

- `User`
- `ActivityEvent`

## Request flow

1. Browser loads the Jinja shell and JavaScript dashboard.
2. The dashboard calls protected JSON endpoints.
3. Session middleware authenticates the user.
4. Service-layer functions perform domain changes.
5. Activity events are recorded after each major mutation.
6. Guidance runs are stored so the latest plan can be exported later.

## Security model

- Signed session cookies
- CSRF protection on mutating routes
- Role-based access
  - `admin`: full access, user management
  - `navigator`: write access to care cases
  - `caregiver`: write access to care cases
  - `viewer`: read-only access
- Security headers and optional HTTPS redirect

## Deployment model

- Docker-based web service
- Alembic migrations on startup through `start.sh`
- Managed Postgres in shared environments
- Render blueprint in `render.yaml`

## Why this architecture works

- The app is simple enough to deploy fast
- The service layer keeps domain logic testable
- Guidance runs are persisted instead of generated ephemerally
- The product can grow into richer AI or data integrations without rewriting the core case model
