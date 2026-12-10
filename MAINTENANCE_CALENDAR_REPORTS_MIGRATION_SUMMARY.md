# FleetCare Maintenance Calendar and Reports
## End-to-End Technical Implementation Report

**Prepared:** 10 December 2026  
**Scope:** Maintenance appointment scheduling, the maintenance calendar, fleet reports, the Supabase migration, and their deployment/verification status.

## 1. Executive summary

FleetCare has an end-to-end implementation for recording a maintenance appointment, exposing calendar events through the API, and rendering an interactive calendar in React. The calendar combines two kinds of events:

1. Timed maintenance appointments stored on `maintenance_requests.scheduled_at`.
2. All-day due dates from active `service_schedules`.

The reports page presents five report areas: operating costs, maintenance activity, fleet utilization, fuel usage, and service/document compliance. Its API aggregates report data through a Supabase PostgreSQL function and returns typed JSON through Django REST Framework (DRF).

**Important deployment status:** the source migration exists, but its successful execution against the FleetCare Supabase project has not been observed or confirmed. The previously reported `maintenance_requests.scheduled_at does not exist` error is consistent with the production Supabase schema still lacking that column. Building or restarting Docker containers does not apply this SQL migration.

## 2. Scope and product behavior

The implementation adds:

- A manager action to schedule or reschedule a maintenance request.
- A monthly calendar with a six-week grid, navigation between months, a “Today” control, and a monthly service agenda.
- Combined display of timed appointments and date-only service schedule due dates.
- A reports page reachable from the main navigation and dashboard shortcuts.
- A report overview endpoint with optional date-range parameters.
- An additive Supabase migration for the appointment timestamp, a supporting index, and the required scheduling/reporting functions.

The selected calendar timezone is **Asia/Kolkata**. Appointment times are stored as timezone-aware instants (`timestamptz`) and rendered in that timezone. Service schedule due dates remain date-only and appear as all-day events.

## 3. Architecture and data flow

```text
React UI
  ├─ Schedule action ── POST /maintenance-requests/{id}/schedule/
  │                       └─ DRF validation/role check
  │                           └─ Supabase RPC schedule_fleetcare_maintenance
  │                               └─ maintenance_requests.scheduled_at
  ├─ Calendar page ──── GET /maintenance-calendar/events/?start=...&end=...
  │                       └─ DRF range validation
  │                           ├─ Supabase REST select: maintenance_requests
  │                           └─ Supabase REST select: service_schedules
  │                               └─ normalize/sort to calendar event DTOs
  └─ Reports page ───── GET /reports/overview/
                          └─ DRF role/date validation
                              └─ Supabase RPC fleetcare_report_overview
                                  ├─ fleetcare_cost_report
                                  └─ maintenance/fleet/fuel/compliance aggregates
```

The frontend calls the versioned API through the shared `apiRequest` service. That service obtains the Supabase Auth access token and sends it as a Bearer token to DRF. The backend’s `SupabaseClient` then uses Supabase Auth/Data API endpoints and forwards the authenticated user token to table reads and RPC calls. The report function uses `SECURITY INVOKER`, preserving the caller’s database permissions and row-level security (RLS) policies.

## 4. Data model and migration

### 4.1 Appointment field

`MaintenanceRequest` has an optional `scheduled_at` datetime:

- Django model: `backend/apps/maintenance/models.py`
- Django schema-state migration: `backend/apps/maintenance/migrations/0003_maintenancerequest_scheduled_at.py`
- Supabase project migration: `supabase/migrations/20261210150000_maintenance_calendar_and_reports.sql`

The field is nullable because a maintenance request may exist before it is scheduled. The Supabase migration adds:

```sql
alter table public.maintenance_requests
    add column if not exists scheduled_at timestamptz;

create index if not exists maintenance_requests_scheduled_at_idx
    on public.maintenance_requests (scheduled_at)
    where scheduled_at is not null;
```

The partial index targets rows with appointments, which are the rows used by the calendar’s timestamp range query. The Django migration adds the corresponding optional field and an ORM index for Django’s model state. The Supabase SQL migration is the step that changes the remote `public.maintenance_requests` table used by the application’s Supabase Data API.

### 4.2 Scheduling RPC

`public.schedule_fleetcare_maintenance(bigint, timestamptz)`:

- Requires the caller to satisfy `public.is_fleetcare_manager()`; this covers Admin and Fleet Manager roles.
- Rejects a missing appointment time or a time not later than the database’s current time.
- Locks the target request using `SELECT ... FOR UPDATE`.
- Returns a not-found error for an unknown request.
- Allows scheduling only when the request status is `submitted`, `approved`, or `assigned`.
- Updates only `scheduled_at`; scheduling does not itself change the maintenance workflow status.
- Returns the updated maintenance request row.

The function is `SECURITY DEFINER` with an empty `search_path`, qualifies object names in `public`, revokes execution from `PUBLIC` and `anon`, and grants execution to `authenticated`. DRF performs corresponding role, timestamp-offset, and future-time validation before invoking it; the SQL function remains the database-side authority.

### 4.3 Report overview RPC

`public.fleetcare_report_overview(date, date)` returns one JSONB object. It is `STABLE`, uses `SECURITY INVOKER` with an empty `search_path`, revokes execution from `PUBLIC` and `anon`, and grants execution to `authenticated`.

It calls the existing `public.fleetcare_cost_report(...)` function from the initial schema migration. Therefore, the initial FleetCare schema and its existing helper functions must be present before this migration can succeed.

### 4.4 Migration application and verification

The migration is additive: it adds a nullable column and index, then creates or replaces functions and grants. It does not update or delete existing business rows.

The source file is [the maintenance calendar and reports migration](./supabase/migrations/20261210150000_maintenance_calendar_and_reports.sql). Apply its full contents once in a **new query** in the correct FleetCare Supabase project, preserving any other unsaved SQL Editor queries. A successful DDL run may report “Success. No rows returned.”

Verify the column:

```sql
select column_name, data_type, is_nullable
from information_schema.columns
where table_schema = 'public'
  and table_name = 'maintenance_requests'
  and column_name = 'scheduled_at';
```

Verify the functions:

```sql
select routine_name
from information_schema.routines
where routine_schema = 'public'
  and routine_name in (
      'schedule_fleetcare_maintenance',
      'fleetcare_report_overview'
  )
order by routine_name;
```

As of this report, no successful SQL Editor result or post-migration schema check has been observed. Treat the live migration state as **unverified** until these checks return the expected column and both functions.

## 5. Maintenance scheduling workflow

1. An Admin or Fleet Manager opens **Maintenance** and selects **Schedule** or **Reschedule** for an eligible request.
2. The React dialog uses a `datetime-local` input labelled with `Asia/Kolkata`. When editing an existing appointment, the timestamp is converted to the configured timezone for display.
3. Before submission, the frontend validates the input and serializes the selected local time with the `+05:30` offset to an ISO timestamp.
4. The backend action validates the timestamp using `ScheduleMaintenanceSerializer`. A timezone offset is required; naive timestamps are rejected. The view also rejects timestamps at or before `timezone.now()`.
5. DRF checks the manager role, then calls `schedule_fleetcare_maintenance` with the request ID and aware timestamp.
6. The RPC locks and validates the row, writes `scheduled_at`, and returns the request. The API serializes the updated `scheduled_at` to the client.
7. The maintenance resource can display the timestamp, and the calendar retrieves it in the appropriate visible date range.

Example request:

```http
POST /api/v1/maintenance-requests/31/schedule/
Authorization: Bearer <Supabase access token>
Content-Type: application/json

{"scheduled_at":"2026-12-12T10:00:00+05:30"}
```

The API also exposes this action as **Reschedule** when a request already has a `scheduled_at` value. Admins and Fleet Managers may schedule requests in `submitted`, `approved`, or `assigned` status; the UI presents the action for those statuses. The SQL function independently enforces the same permitted-status set.

## 6. Calendar API and UI

### 6.1 API contract

```http
GET /api/v1/maintenance-calendar/events/?start=2026-12-01&end=2027-01-11
Authorization: Bearer <Supabase access token>
```

Both `start` and `end` are required and must be exact `YYYY-MM-DD` dates. The endpoint rejects malformed dates, missing bounds, a reversed range, and a range spanning 93 or more days between its endpoints. This permits at most 93 inclusive calendar dates.

The endpoint reads two sources:

- **Maintenance events:** requests whose `scheduled_at` falls within the requested range, excluding `rejected` and `cancelled` statuses. The lower bound is midnight on `start` in Asia/Kolkata; the upper bound is midnight on the day after `end`, exclusive. Results are ordered by `scheduled_at`.
- **Service due events:** active service schedules whose `next_due_date` falls inclusively between `start` and `end`, ordered by due date.

Each source is requested with a maximum of 1,000 rows. The endpoint asks Supabase for an exact count and returns a validation error if the range would silently truncate results.

Both sources are normalized into this event shape:

```json
{
  "id": "maintenance-31",
  "kind": "maintenance",
  "title": "Brake inspection",
  "starts_at": "2026-12-12T10:00:00+05:30",
  "all_day": false,
  "status": "approved",
  "priority": "high",
  "vehicle_id": 8,
  "vehicle_label": "FC-ABCD · KA01AB1234"
}
```

Service due events use `kind: "service_due"`, `all_day: true`, and their ISO date as `starts_at`. Events from both sources are sorted by start value before the response is returned.

### 6.2 UI behavior

`CalendarPage` in `frontend/src/App.jsx`:

- Builds a 42-day (six-week) grid for the selected month, including adjacent-month dates needed to complete the grid.
- Uses the same date range for the API query, so those adjacent days can display events too.
- Shows previous/next month and Today controls.
- Converts timed events to an Asia/Kolkata day key and formats appointment times in Asia/Kolkata. All-day service due events remain on their date.
- Displays up to three events in each day cell and a “more” count when there are additional events.
- Shows a service agenda for the selected month, loading indicators, empty states, and a retryable error notice.
- Routes a clicked appointment to maintenance requests and a clicked due date to service schedules.
- Uses `AbortController` to cancel the prior range request when the month changes or the component unmounts.

The calendar link is available from the dashboard quick actions and planning navigation. Mechanics are restricted to their assigned maintenance data by the existing RLS rules; report viewing is not available to the Mechanic role.

## 7. Reports API and report definitions

### 7.1 API and validation

```http
GET /api/v1/reports/overview/?start=2026-01-01&end=2026-01-31
Authorization: Bearer <Supabase access token>
```

Both date parameters are optional. If supplied, each must be exact `YYYY-MM-DD`, and `end` cannot precede `start`. DRF validates before calling the RPC. The API passes ISO date strings (or `null`) to `fleetcare_report_overview`.

`CanViewFleetReports` permits Admins, Fleet Managers, and Viewers. Mechanics receive `403`; the role restriction is covered by an API test. The SQL function is `SECURITY INVOKER`, so its internal reads continue to use RLS.

### 7.2 Response sections and calculations

The overview response contains five sections:

| Section | Included metrics | Date behavior |
|---|---|---|
| `costs` | Total operating spend grouped by currency. Includes maintenance records, fuel purchases (`quantity_litres × unit_price`), and expense records through the existing cost-report function. | Uses the supplied range for each source’s completion/record/expense date. Currency totals are kept separate; unlike currencies are not added together. |
| `maintenance` | Total requests, request counts by status, and completed maintenance cost by currency. | Request totals/status use `created_at` converted to Asia/Kolkata calendar date; completed costs use `completed_on`. |
| `fleet` | Vehicle counts by status; assignment total, active assignment count, and assignment starts/ends in period. | Vehicle and total/active assignment counts are all-time. Period start/end counts use Asia/Kolkata dates. |
| `fuel` | Fill count, litres, and spend grouped by currency. | Uses `recorded_on`. |
| `compliance` | Overdue service schedules, schedules due in the next 30 days, expired documents, and documents expiring in the next 30 days. | Sliding current-date window; these are not filtered by the optional report date range. Overdue schedules include an expired due date **or** a due-kilometre threshold at/below the vehicle odometer. |

The frontend currently requests `/reports/overview/` without `start` or `end`, so its displayed costs, maintenance, fleet, and fuel figures are effectively unbounded/all-time totals; compliance remains a current-date, next-30-day view. Although the API and SQL function accept a date range, the current Reports page does not expose a date-range picker.

The Reports UI renders:

- Operating costs by currency.
- Maintenance requests by status and completed cost by currency.
- Active assignment count, total vehicle count, assignment history count, period start/end counts, and a derived utilization percentage (`active assignments / active vehicles`, rounded to an integer; zero when no active vehicles exist).
- Fuel volume, fill count, and spend by currency.
- Overdue/upcoming service and expired/expiring document counts.

Initial loading uses report skeleton cards. Refreshing shows a loading indicator; request failures are displayed with a retry path rather than being presented as valid zero totals.

## 8. Authorization and data safety

Authorization is enforced by DRF and Supabase; hiding a menu item is not the security boundary.

- Scheduling is restricted by DRF’s `IsManager` check and the SQL RPC’s `is_fleetcare_manager()` check.
- Calendar reads require authentication at the API boundary, and Supabase RLS limits the rows visible to the authenticated user. Admins, Fleet Managers, and Viewers can read fleet operations; a Mechanic’s maintenance visibility is limited to requests assigned to that user. Service schedules are read under their table RLS policy.
- Reports are explicitly allowed for Admin, Fleet Manager, and Viewer by `CanViewFleetReports`. The SQL overview function runs as invoker and is executable only by authenticated users.
- Input range validation, row locking for scheduling, exact-count truncation checks, and server-side authorization reduce the risk of malformed, concurrent, or over-broad requests.

The implementation does not add hard deletes, alter maintenance status as part of scheduling, or combine money across currencies.

## 9. Related implementation files

| Concern | Files |
|---|---|
| Calendar, Reports page, navigation, scheduling dialog | [`frontend/src/App.jsx`](./frontend/src/App.jsx), [`frontend/src/App.css`](./frontend/src/App.css) |
| Shared authenticated API client | [`frontend/src/services/api.js`](./frontend/src/services/api.js) |
| Calendar, report, and dashboard endpoints | [`backend/apps/operations/views.py`](./backend/apps/operations/views.py), [`backend/apps/operations/urls.py`](./backend/apps/operations/urls.py), [`backend/apps/operations/serializers.py`](./backend/apps/operations/serializers.py) |
| Maintenance schedule action and validation | [`backend/apps/maintenance/views.py`](./backend/apps/maintenance/views.py), [`backend/apps/maintenance/serializers.py`](./backend/apps/maintenance/serializers.py), [`backend/apps/maintenance/models.py`](./backend/apps/maintenance/models.py) |
| Django model migration | [`backend/apps/maintenance/migrations/0003_maintenancerequest_scheduled_at.py`](./backend/apps/maintenance/migrations/0003_maintenancerequest_scheduled_at.py) |
| Supabase schema, functions, grants | [`supabase/migrations/20261210150000_maintenance_calendar_and_reports.sql`](./supabase/migrations/20261210150000_maintenance_calendar_and_reports.sql) |
| Existing report helper and RLS policies | [`supabase/migrations/20261210120000_fleetcare_initial.sql`](./supabase/migrations/20261210120000_fleetcare_initial.sql) |
| Regression tests | [`backend/tests/test_release2_api.py`](./backend/tests/test_release2_api.py), [`backend/tests/test_maintenance_api.py`](./backend/tests/test_maintenance_api.py) |
| Setup, workflow, and operator instructions | [`README.md`](./README.md) |

## 10. Tests and verification evidence

The following focused API test command was run while preparing this report:

```powershell
Push-Location backend
python -m pytest -q tests/test_release2_api.py tests/test_maintenance_api.py
Pop-Location
```

**Result: 15 passed.** The relevant tests cover:

- Scheduling with a timezone-aware future datetime and forwarding the authenticated token to the scheduling RPC.
- Rejecting a missing timezone offset and past appointment time before the RPC is called.
- Rejecting a Mechanic’s attempt to schedule.
- Combining a timed maintenance event and an all-day service due event in the calendar response.
- Converting the requested calendar date range to Asia/Kolkata bounds.
- Rejecting missing, reversed, and overlong calendar date ranges without making Supabase reads.
- Returning every report overview section and passing date filters to the RPC.
- Rejecting invalid report date order before the RPC and denying Mechanic access.

Earlier project validation also reported a broader backend test pass, Django system/migration checks, and successful frontend lint/build. Those are historical results from the implementation work; this report’s focused test result is the fresh test evidence above.

Live Supabase SQL execution, Auth sign-in, RLS behavior against the real project, and authenticated browser workflows have **not** been verified by the focused mocked API tests.

## 11. Deployment and operational runbook

### 11.1 Apply the remote migration

1. Open the SQL Editor for the intended FleetCare Supabase project.
2. Create a fresh query; do not overwrite another query containing unsaved work.
3. Paste the complete contents of `supabase/migrations/20261210150000_maintenance_calendar_and_reports.sql`.
4. Run it once and capture the actual editor result.
5. Run the column and function verification queries in §4.4.
6. If SQL reports an error, keep the exact error and do not repeatedly rerun the migration without diagnosis.

This migration must be applied to the Supabase project. `docker compose up --build` only builds/restarts the frontend and backend containers; the Compose configuration does not execute Supabase SQL migrations.

### 11.2 Rebuild local containers

From the repository root in PowerShell:

```powershell
docker compose --env-file .env -f deployment\docker-compose.yml up --build -d
docker compose --env-file .env -f deployment\docker-compose.yml ps
```

The frontend is exposed at `http://localhost:5173`; Django is exposed at `http://localhost:8000`. Useful unauthenticated service checks are:

- `GET http://localhost:5173/` — expected `200`.
- `GET http://localhost:8000/api/schema/` — expected `200`.

After signing in with a user in the intended Supabase project, test:

- `GET /api/v1/maintenance-calendar/events/?start=<YYYY-MM-DD>&end=<YYYY-MM-DD>`
- `GET /api/v1/reports/overview/`
- `POST /api/v1/maintenance-requests/{id}/schedule/` with a future ISO timestamp carrying `+05:30`.

An unauthenticated request to protected API endpoints should not be treated as an application/schema verification; authenticate with the appropriate role and verify both successful data access and denied operations for unauthorized roles.

### 11.3 Current observed status

- The SQL migration source is present and code/tests are in place.
- The Supabase SQL Editor was previously observed rendering blank, so a successful migration run was not captured. The live column/function state therefore remains unverified.
- Docker containers were rebuilt and recreated. A subsequent health check observed both containers `Up`, with the frontend root and Django schema endpoints returning `200`.
- No live authenticated calendar/report call against Supabase is claimed as complete here.

## 12. Outstanding work and acceptance checklist

- [ ] Apply the Supabase SQL migration to the correct project.
- [ ] Confirm `public.maintenance_requests.scheduled_at` exists and is nullable.
- [ ] Confirm both new SQL functions exist and are executable by `authenticated`.
- [ ] Sign in as Admin or Fleet Manager; schedule and reschedule a future request.
- [ ] Confirm a past timestamp, missing offset, invalid status, or non-manager schedule attempt is rejected.
- [ ] Verify a scheduled request appears at the correct Asia/Kolkata date/time.
- [ ] Verify active service schedule due dates appear as all-day calendar events.
- [ ] Verify RLS behavior for Admin, Fleet Manager, Viewer, and Mechanic.
- [ ] Verify report values with known sample records and ensure totals stay grouped by currency.
- [ ] Decide whether the Reports page should add date-range controls; the API supports optional dates, but the current UI does not expose them.
- [ ] Capture screenshots and live test evidence for the academic project report/demo.

## 13. Out of scope

This implementation does not add calendar invitations, email/SMS reminders, Celery/Redis scheduling, PDF/CSV export, GPS tracking, predictive maintenance, or a date-range filter UI for Reports.
