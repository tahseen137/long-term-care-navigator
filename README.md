# AI Long-Term Care Navigator

AI Long-Term Care Navigator is a production-ready care coordination workspace for families, care navigators, and support teams managing aging adults. It stores persistent care cases, tracks support contacts, tasks, appointments, and medications, generates guidance snapshots, and protects the workspace with account-based access plus an audit feed.

## What it does

- Stores persistent care cases with recipient, caregiver, and goal context
- Tracks support contacts, care tasks, appointments, and medications
- Generates guidance snapshots with alert flags, scores, and recommended next actions
- Exports case JSON, timeline CSV, and care-plan markdown
- Supports case intake from CSV for navigator teams onboarding many families
- Protects the workspace with account login, signed sessions, CSRF protection, and role-based access
- Gives admins in-app user management for navigators, caregivers, viewers, and additional admins
- Captures a persistent audit feed for logins, user changes, case changes, and guidance runs

## Product scope

This product is designed for coordination and planning, not medical diagnosis or clinical decision-making. It helps users keep long-term care work visible, shared, and organized between visits and escalations.

## Stack

- FastAPI
- SQLAlchemy
- Alembic
- Pydantic and pydantic-settings
- Jinja2
- Vanilla JavaScript and CSS dashboard
- pytest with coverage gates
- Docker and Render deployment config

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

## Test

```bash
python -m pytest
```

## Core API

- `GET /health`
- `GET /ready`
- `GET /api/session`
- `POST /api/session/login`
- `POST /api/session/logout`
- `GET /api/activity`
- `GET /api/admin/users`
- `POST /api/admin/users`
- `PATCH /api/admin/users/{user_id}`
- `GET /api/reference/case-template.csv`
- `GET /api/cases`
- `POST /api/cases`
- `POST /api/cases/import-csv`
- `GET /api/cases/{care_case_id}`
- `PATCH /api/cases/{care_case_id}`
- `DELETE /api/cases/{care_case_id}`
- `POST /api/cases/{care_case_id}/support-members`
- `POST /api/cases/{care_case_id}/tasks`
- `POST /api/cases/{care_case_id}/appointments`
- `POST /api/cases/{care_case_id}/medications`
- `POST /api/cases/{care_case_id}/guidance`
- `GET /api/cases/{care_case_id}/export`
- `GET /api/cases/{care_case_id}/timeline.csv`
- `GET /api/cases/{care_case_id}/guidance/latest.md`

## Production notes

- Use `DATABASE_URL` for Postgres in shared environments
- Set `BOOTSTRAP_ADMIN_USERNAME`, `BOOTSTRAP_ADMIN_PASSWORD`, and `SESSION_SECRET` before launch
- Keep `AUTO_CREATE_SCHEMA=false` in production and let Alembic own schema changes
- Render deployment uses `start.sh`, which runs `alembic upgrade head` before starting Uvicorn
- See `docs/launch-readiness.md` for the launch checklist

## Key docs

- `docs/architecture.md`
- `docs/business-proposal.md`
- `docs/marketing-plan.md`
- `docs/launch-readiness.md`
