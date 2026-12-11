# FleetCare

FleetCare is an original college project for vehicle maintenance and fleet management. It uses React, Django REST Framework, Supabase Auth, Supabase's Postgres Data API, and PostgreSQL Row Level Security (RLS).

## Architecture

- React signs users in with Supabase Auth using the project URL and publishable key.
- Django REST Framework validates each Supabase access token, loads the user's FleetCare profile, and applies API-level role checks.
- Data requests are sent to Supabase's PostgREST Data API with the user's access token. RLS policies enforce access again in PostgreSQL.
- Atomic business operations use PostgreSQL functions (RPCs) in the SQL migration.
- The backend-only Supabase secret key is used for Supabase Auth Admin user-management calls. It is not sent to React and is not used for normal data requests.
- The application does not connect to Postgres with a database URL. Do not configure `DATABASE_URL` or expose a database password to Django or React.

## Implemented scope

- **MVP:** accounts and role permissions; vehicles and drivers; assignment history; maintenance requests, explicit status actions, completion records and status history; dashboard; audit log; tests.
- **Release 2:** service schedules and overdue indicators; scheduled maintenance appointments and a calendar; fuel and expense records; cost, maintenance, utilization, fuel and service-compliance reports.
- **Not in scope:** Celery/Redis reminders, PDF/CSV exports, GPS, or predictive maintenance.

The project is single-organization, uses kilometres, and stores a three-letter currency code per monetary record. Cost reports keep currencies separate. Mechanics are FleetCare users with the `mechanic` role.

## Technology

- Python 3.13; Django 5.2.1; Django REST Framework 3.16.0
- Supabase Auth and Postgres Data API; PostgreSQL RLS
- React 19; Vite 6; `@supabase/supabase-js`
- pytest 8.4.2, pytest-django 4.11.1, and DRF `APIClient`

Python versions are pinned in `requirements.txt`; JavaScript dependencies are locked in `frontend/package-lock.json`.

## Configure Supabase

### 1. Apply the schema and RLS migration

In the Supabase Dashboard, open **SQL Editor**, create a query, paste the contents of [the FleetCare migration](supabase/migrations/20261210120000_fleetcare_initial.sql), and run it once in the intended project. It creates the application tables, constraints, triggers, RPC functions, grants, and RLS policies. Review the project and back up any data before applying SQL. Do not run this initial migration a second time.

If that initial migration has already been applied, do not run it again. Apply [the vehicle tracking-code migration](supabase/migrations/20261210135000_vehicle_tracking_code.sql) once instead. It backfills existing vehicles and makes new tracking codes database-generated.

After the initial and vehicle tracking-code migrations are in place, apply [the maintenance calendar and reports migration](supabase/migrations/20261210150000_maintenance_calendar_and_reports.sql) once. It adds the optional maintenance appointment timestamp, a manager-checked scheduling function, and an RLS-aware report overview function.

Then apply [the query performance migration](supabase/migrations/20261211100000_fleetcare_query_performance.sql) once. It adds trigram search indexes and targeted filter indexes, simplifies dashboard/report aggregation, and removes document-expiry counts from the active dashboard/report functions. Do not rerun an already-applied migration.

This schema setup is separate from application connectivity: publishable keys cannot create database tables. Using the Dashboard SQL Editor avoids a direct Postgres connection string. A CLI workflow is also possible, but `supabase db push` requires the Supabase CLI to be linked to the project and database credentials locally; never put the database password in `.env` for this app or share it in chat.

### 2. Create the first Admin

After applying the migration, create an email/password user in **Authentication > Users** in the Supabase Dashboard. New profiles default to the `viewer` role. In SQL Editor, promote that account using its email:

```sql
update public.profiles
set role = 'admin'
where lower(email) = lower('admin@example.com');
```

Replace the example address with the account you just created. Verify that exactly one row was updated. Afterwards, Admins can create and manage FleetCare accounts through `POST /api/v1/users/`; Supabase Auth's email provider must be enabled.

### 3. Add application settings

In Supabase **Settings > API Keys**, copy the Project URL, publishable key, and a server-side secret key. Copy [.env.example](.env.example) to `.env` and set:

```dotenv
DJANGO_SECRET_KEY=<a-long-random-Django-secret>
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
SUPABASE_SECRET_KEY=sb_secret_...
CORS_ALLOWED_ORIGINS=http://localhost:5173
```

Keep the `sb_secret_...` key only in the root `.env` for Docker Compose or in the backend's secret manager in deployment. Never use it in a `VITE_` variable, commit it, or send it in chat. The URL and publishable key are public client configuration, but should still be configured from your own Supabase project. Do not add a Postgres connection string or database password.

The database password shared earlier in this conversation was exposed. Reset it in Supabase before using it again; FleetCare does not need that password for API traffic.

## Run with Docker Desktop on Windows

1. Copy and edit the root environment file:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   Generate a Django secret if needed:

   ```powershell
   py -c "import secrets; print(secrets.token_urlsafe(50))"
   ```

   Paste the generated value as `DJANGO_SECRET_KEY`, then fill in the Supabase URL and keys from the Dashboard.

2. Start the frontend and backend:

   ```powershell
   docker compose --env-file .env -f deployment\docker-compose.yml up --build
   ```

3. Open `http://localhost:5173`. The DRF API is at `http://localhost:8000/api/v1/`; OpenAPI documentation is at `http://localhost:8000/api/docs/`.

Stop the local app containers with `Ctrl+C`, or in a second terminal run:

```powershell
docker compose --env-file .env -f deployment\docker-compose.yml down
```

This stack does not run a local Postgres service and does not migrate a Django ORM database. `down` only stops FleetCare's app containers; it does not stop or delete your Supabase project.

## Run locally without Docker

From the repository root, create a Python environment and install dependencies:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DJANGO_SECRET_KEY = (py -c "import secrets; print(secrets.token_urlsafe(50))")
$env:DJANGO_DEBUG = "true"
$env:SUPABASE_URL = "https://<project-ref>.supabase.co"
$env:SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
$env:SUPABASE_SECRET_KEY = "sb_secret_..."
$env:CORS_ALLOWED_ORIGINS = "http://localhost:5173"
.\.venv\Scripts\python.exe backend\manage.py check
.\.venv\Scripts\python.exe backend\manage.py runserver
```

Set the environment values in the PowerShell window running Django. Django does not automatically load `.env`; Docker Compose loads the root `.env` for you.

For the React development server, create `frontend\.env.local` with only the public client values:

```dotenv
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_SUPABASE_URL=https://<project-ref>.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
```

Then run:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Never put `SUPABASE_SECRET_KEY` or a database password in `frontend\.env.local`.

## Roles and authorization

| Role | Access |
|---|---|
| Admin | Manage accounts and roles; manage operational data; view audit history |
| Fleet Manager | Manage vehicles, drivers, assignments, maintenance, Release 2 records and reports |
| Mechanic | Read assigned maintenance work and start/complete work assigned to them |
| Viewer | Read-only access to information allowed by RLS |

Authorization is enforced by DRF permissions and Supabase RLS, not only by the React interface. There is no public account registration flow.
Fleet reports are available to Admins, Fleet Managers and Viewers; Mechanics only see their assigned maintenance appointments in the calendar.

## Data model

The SQL migration is the source of truth for Supabase tables and constraints:

- `profiles` links a Supabase Auth user to a FleetCare role.
- `vehicles` have an internal numeric primary key for foreign keys and a separate, immutable `vehicle_code` (`FC-` plus a random UUID) for display/search. The database generates the code; it is not a GPS tracker.
- `vehicles` and `drivers` have one-to-many relationships with `vehicle_assignments`; each assignment links one vehicle to one driver and preserves history.
- `vehicles` has many `maintenance_requests`, `service_schedules`, `fuel_records`, and `expenses`.
- A maintenance request belongs to a vehicle and requester, may reference an assigned mechanic and an optional `scheduled_at` appointment time, and has append-only `maintenance_status_history` rows. It can have one protected `maintenance_record`.
- `audit_logs` records an actor, action, target, details, and timestamp.
- The initial schema includes a `vehicle_documents` metadata table, but FleetCare does not upload or store document files. The Documents UI/API and its alerts have been removed from the active product scope; the table and any existing rows are intentionally retained rather than dropped.

History-bearing foreign keys use restrictive deletion behavior. Retire/deactivate records rather than deleting operational history. Registration numbers and licence numbers are normalized; database indexes and triggers enforce uniqueness and odometer monotonicity. Monetary values use PostgreSQL `numeric` and Python `Decimal`.

## API outline

All application endpoints use `/api/v1/`. Sign-in and token refresh are handled by Supabase Auth in the React client; send its access token as `Authorization: Bearer <access-token>` when calling the DRF API.

| Endpoint | Purpose |
|---|---|
| `GET /auth/status/`, `GET /users/me/` | Check authentication and current profile |
| `/users/` | Admin-only user listing, creation, and partial updates |
| `GET /mechanics/` | Manager-only search of active mechanic profiles for maintenance assignment |
| `/vehicles/`, `/drivers/` | Searchable/filterable fleet records |
| `/assignments/`, `/assignments/{id}/end/` | Create, list, and end assignments |
| `/maintenance-requests/` | Create/list requests and inspect request details/history |
| `/maintenance-requests/{id}/approve/`, `/assign/`, `/schedule/`, `/start/`, `/reject/`, `/cancel/`, `/complete/` | Explicit maintenance workflow actions |
| `/maintenance-records/` | Completed service history |
| `/service-schedules/`, `/fuel-records/`, `/expenses/` | Release 2 records |
| `/dashboard/summary/`, `/maintenance-calendar/events/` | Dashboard and calendar appointments/service due dates; calendar takes required `start` and `end` dates |
| `/reports/overview/`, `/reports/costs/` | Maintenance, fleet utilization, fuel, compliance and currency-separated cost reports |
| `/audit-logs/` | Authorized audit history |
| `/api/schema/`, `/api/docs/` | OpenAPI schema and Swagger UI |

List endpoints support page-number pagination (`page`, `page_size`, maximum 100), `search`, supported filters, and `ordering`. They fetch one extra row to determine whether another page exists rather than running a potentially expensive exact `COUNT(*)`; `count` is `null`, while `next`/`previous` remain available. Search uses trigram indexes after the query performance migration is applied. Resource pages expose server-side status, priority, category, active-state, and date filters where applicable. For example, `GET /api/v1/maintenance-requests/?status=in_progress&priority=urgent` filters requests; `GET /api/v1/assignments/?assignment_status=active` returns active assignments. Service Schedules, Fuel, and Expenses forms use a debounced searchable vehicle picker; their lists display tracking IDs while the API retains the numeric vehicle foreign key. No hard-delete API is exposed. Status changes use explicit workflow endpoints; generic maintenance status updates are not available.

The current implementation and migration verification checklist are documented in [the end-to-end technical report](MAINTENANCE_CALENDAR_REPORTS_MIGRATION_SUMMARY.md) and its [PDF version](MAINTENANCE_CALENDAR_REPORTS_MIGRATION_SUMMARY.pdf).

`GET /api/v1/vehicles/?include_inactive=true` returns active and inactive vehicles, excluding retired ones, for maintenance request selection.

### Maintenance workflow

`submitted -> approved -> assigned -> in_progress -> completed`

Submitted, approved, or assigned requests may be rejected or cancelled with a non-empty reason. Cancellation after work starts is disallowed. Only an Admin or Fleet Manager may approve, assign, reject, or cancel. Assignment requires an active Mechanic account. Only the assigned Mechanic or a manager may start/complete work. Completion requires service details, a non-future date, non-decreasing odometer, a decimal cost, and a three-letter currency. PostgreSQL functions make assignment and completion operations atomic.

## End-to-end walkthrough in the frontend

1. **Start and sign in.** Start the Docker services using the command above and open `http://localhost:5173`. Sign in with an account that already exists in Supabase Auth and has a FleetCare profile/role. There is no public registration form.
2. **Create fleet records (Admin or Fleet Manager).** Open **Vehicles > Add Vehicle** and enter its registration, make, model, year, and current odometer. Save it; FleetCare assigns an immutable `FC-...` tracking code. Open **Drivers > Add Driver** and enter the driver's details, licence number, and a future licence expiry date.
3. **Assign a driver to a vehicle.** Open **Assignments > Add Assignment**. Type a tracking code or registration into the vehicle selector and a name/licence into the driver selector; results are searched after a short debounce. Choose both results, enter the odometer-out reading, and save. The form submits the internal IDs behind the selected labels. A vehicle and a driver can each have only one active assignment; the API/database remain authoritative if another manager creates a conflicting assignment at the same time. Use **End assignment** later and enter the return odometer; the historical row remains visible.
4. **Run a maintenance workflow (Admin/Fleet Manager, then Mechanic).** In **Maintenance**, search for a vehicle by tracking code or registration; the selector is debounced and allows inactive vehicles but excludes retired ones. Create the request. A manager can approve it, search for and select an active Mechanic by name or email, and schedule or reschedule the appointment. Mechanic search is debounced and served by the manager-only `/api/v1/mechanics/` endpoint. Appointment times use Asia/Kolkata. Open **Maintenance calendar** to see timed appointments alongside date-only service schedule due dates. The Mechanic signs in, opens the request, selects **Start work**, and later **Complete** with service details, completion date, odometer, cost, and currency. Managers can also reject/cancel where allowed; those actions require a reason. Check **Service history** for completed records.
5. **Use Release 2 operations (Admin or Fleet Manager).** Add a **Schedule** with service intervals and due date/odometer; record **Fuel** purchases and **Expenses** against vehicles. **Reports** shows operating costs by currency, maintenance status and completion costs, fleet assignments/utilization, fuel volume/spend, and service schedule compliance. **Overview** provides fleet and maintenance totals. Record odometer values accurately; they cannot move backwards.
6. **Manage users and review changes (Admin).** Open **Team access** to create accounts and select their roles. Test each role by signing out and signing in with that account: Mechanics see their maintenance workflow, Viewers have read-only access, and managers can perform operational work. Open **Audit trail** to inspect important changes.

If a form fails, read its validation message first. Common causes are a duplicate registration/licence, an inactive vehicle or driver, an expired licence, an odometer reading below the last recorded value, or a role that lacks permission. The interface hides actions a role cannot use, and the API/RLS checks access independently.

## Seed synthetic demo data

The script uses the authenticated FleetCare API, not direct database writes, so Supabase RLS and audit triggers remain active. It does not create the first Admin account: create that account in **Authentication > Users**, then promote its `public.profiles` row in SQL Editor:

```sql
update public.profiles
set role = 'admin'
where lower(email) = lower('fleetcare.admin.demo@example.com');
```

Set the account password yourself and do not share it. Start the Docker services, then from the repository root run:

```powershell
.\.venv\Scripts\python.exe backend\scripts\seed_demo_data.py
.\.venv\Scripts\python.exe backend\scripts\seed_demo_data.py --apply
```

The first command is a no-write dry run. The apply command asks you to confirm the configured project reference and type `SEED`, then prompts for the Admin password without echoing it. It creates any missing Fleet Manager, Mechanic, and Viewer demo accounts using unique random passwords; those passwords are saved locally in the Git-ignored `.fleetcare-demo-credentials.json`. It seeds synthetic Indian fleet data with INR values and verifies the API records, workflow history, audit log, dashboard, and cost report. It does not delete data. Do not use weak or shared passwords, and run it only against the project you intend to populate.

## Tests and checks

Tests use mocked Supabase responses and do not require your project credentials or a live Supabase connection:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -q
.\.venv\Scripts\python.exe backend\manage.py check
Set-Location frontend
npm.cmd run lint
npm.cmd run build
```

To verify a real project, confirm the schema is present in Supabase, create/promote the initial Admin, start the app, sign in, and exercise the workflows below. Live Auth, RLS, SQL migration, Postman, and browser validation must be performed against your own project; they are not claimed as completed here.

## Postman smoke test

1. Sign in through the UI, or call `POST https://<project-ref>.supabase.co/auth/v1/token?grant_type=password` with the publishable key in the `apikey` header and `{"email":"<email>","password":"<password>"}` as JSON. Use the returned `access_token` as a Postman Bearer token.
2. Call `GET /api/v1/users/me/` and confirm the role is `admin`.
3. Create a vehicle and driver; create an assignment. Attempt to assign the same vehicle or driver again before ending the first assignment; the database should reject the conflict.
4. Create a maintenance request; approve, assign it to a Mechanic, and choose a future appointment time. Verify it in the calendar, then sign in as that Mechanic to start and complete the request with all service fields.
5. Sign in as a Viewer and confirm a write request returns `403`.
6. Check `/api/v1/dashboard/summary/`, `/api/v1/maintenance-calendar/events/?start=2026-04-01&end=2026-04-30`, `/api/v1/reports/overview/`, `/api/v1/audit-logs/`, and `/api/schema/`.

## Project status

- **Implemented in this workspace:** Supabase Auth/Data API integration, API token validation, DRF/RLS authorization design, SQL schema and workflow functions, React login, maintenance calendar and appointment scheduling, multi-section reports, Docker Compose, OpenAPI wiring, and mocked backend tests.
- **User-reported:** the Supabase schema tables were created; this was not independently verified in this workspace.
- **Still required in your Supabase project:** apply the maintenance calendar and reports migration, configure Auth, create/promote the first Admin, and put your own URL and keys in local environment settings.
- **Not verified against live Supabase:** SQL migration execution, Auth sign-in, RLS behavior, and end-to-end Postman/browser flows.
- **Not included:** optional Celery/Redis reminders, exports, GPS, and predictive maintenance.
