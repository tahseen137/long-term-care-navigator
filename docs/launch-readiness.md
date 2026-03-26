# Launch Readiness Checklist

## Product checks

- Create, view, and delete care cases
- Add support members, tasks, appointments, and medications
- Generate guidance and export care plans
- Verify admin user creation and role changes
- Verify activity feed entries for user and case actions

## Security checks

- Set `SESSION_SECRET`
- Set `BOOTSTRAP_ADMIN_USERNAME`
- Set `BOOTSTRAP_ADMIN_PASSWORD`
- Confirm HTTPS redirect is enabled in production
- Confirm trusted hosts are restricted to the deployed domain
- Rotate bootstrap password after first admin login

## Data checks

- Set `DATABASE_URL` to managed Postgres
- Set `AUTO_CREATE_SCHEMA=false`
- Keep `RUN_DB_MIGRATIONS=true`
- Confirm `alembic upgrade head` succeeds in the target environment

## Operational checks

- Confirm `/health` returns `200`
- Confirm `/ready` returns `200`
- Run the full test suite before each deploy
- Verify timeline CSV and care-plan markdown downloads
- Verify anonymous users are redirected to `/login` when auth is enabled

## Pilot rollout checks

- Seed at least one admin account
- Prepare sample case import CSV for onboarding demos
- Decide the first pilot segment: employer caregiver benefit, navigator agency, or private concierge care team
- Prepare support documentation for account setup and pilot onboarding
