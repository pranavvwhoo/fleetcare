import argparse
from datetime import date, timedelta
import getpass
import json
import os
from pathlib import Path
import secrets
import stat
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[2]
CREDENTIALS_FILE = ROOT / ".fleetcare-demo-credentials.json"
FLEETCARE_API_TIMEOUT_SECONDS = 60
DEMO_USERS = (
    {
        "email": "fleetcare.manager.demo@example.com",
        "first_name": "Kavya",
        "last_name": "Desai",
        "role": "fleet_manager",
    },
    {
        "email": "fleetcare.mechanic.demo@example.com",
        "first_name": "Arjun",
        "last_name": "Rao",
        "role": "mechanic",
    },
    {
        "email": "fleetcare.viewer.demo@example.com",
        "first_name": "Ananya",
        "last_name": "Nair",
        "role": "viewer",
    },
)


class SeedError(RuntimeError):
    def __init__(self, message, retryable=False):
        super().__init__(message)
        self.retryable = retryable


def load_root_env():
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        name, _, value = text.partition("=")
        name = name.strip()
        value = value.strip().strip("\"'")
        if name:
            os.environ.setdefault(name, value)


def request_json(url, method="GET", headers=None, body=None, timeout=20):
    request_headers = {"Accept": "application/json"}
    request_headers.update(headers or {})
    encoded_body = None
    if body is not None:
        encoded_body = json.dumps(body).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    request = Request(url, data=encoded_body, headers=request_headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = response.read()
            return json.loads(payload.decode("utf-8")) if payload else None
    except HTTPError as exc:
        host = urlsplit(url).hostname or "the configured server"
        raise SeedError(
            f"{method} request to {host} failed with HTTP {exc.code}.",
            retryable=exc.code in {502, 503, 504},
        ) from exc
    except (URLError, TimeoutError) as exc:
        host = urlsplit(url).hostname or "the configured server"
        reason = getattr(exc, "reason", None)
        timed_out = isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError)
        problem = "timed out" if timed_out else "could not connect"
        raise SeedError(
            f"{method} request to {host} {problem}. Check the network and configured URL.",
            retryable=True,
        ) from exc
    except json.JSONDecodeError as exc:
        raise SeedError("The server returned an invalid JSON response.") from exc


class FleetCareAPI:
    def __init__(self, base_url, access_token):
        self.base_url = base_url.rstrip("/")
        self.access_token = access_token

    def request(self, path, method="GET", params=None, body=None):
        query = f"?{urlencode(params)}" if params else ""
        url = f"{self.base_url}/{path.lstrip('/')}{query}"
        attempts = 3 if method.upper() == "GET" else 1
        for attempt in range(attempts):
            try:
                return request_json(
                    url,
                    method=method,
                    headers={"Authorization": f"Bearer {self.access_token}"},
                    body=body,
                    timeout=FLEETCARE_API_TIMEOUT_SECONDS,
                )
            except SeedError as exc:
                if not exc.retryable or attempt + 1 == attempts:
                    raise
                delay = 2 ** attempt
                print(
                    f"Temporary GET failure; retrying in {delay} second(s).",
                    file=sys.stderr,
                )
                time.sleep(delay)

    def list(self, path, params=None):
        response = self.request(path, params={"page_size": "100", **(params or {})})
        if isinstance(response, dict) and isinstance(response.get("results"), list):
            return response["results"]
        if isinstance(response, list):
            return response
        raise SeedError(f"Expected a list response from {path}.")

    def create(self, path, body):
        return self.request(path, method="POST", body=body)

    def action(self, path, body=None):
        return self.request(path, method="POST", body=body or {})


def sign_in(supabase_url, publishable_key, email, password):
    url = f"{supabase_url.rstrip('/')}/auth/v1/token?grant_type=password"
    response = request_json(
        url,
        method="POST",
        headers={"apikey": publishable_key},
        body={"email": email, "password": password},
    )
    token = response.get("access_token") if isinstance(response, dict) else None
    if not token:
        raise SeedError("Supabase sign-in did not return an access token.")
    return token


def save_demo_credentials(credentials):
    temporary_file = CREDENTIALS_FILE.with_suffix(".tmp")
    temporary_file.write_text(
        json.dumps(
            {
                "warning": "Local demo credentials. Do not commit or share this file.",
                "users": credentials,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    try:
        os.chmod(temporary_file, stat.S_IREAD | stat.S_IWRITE)
        os.replace(temporary_file, CREDENTIALS_FILE)
    except OSError as exc:
        temporary_file.unlink(missing_ok=True)
        raise SeedError("Could not safely save the local demo credentials file.") from exc


def read_demo_credentials():
    if not CREDENTIALS_FILE.exists():
        return {}
    try:
        contents = json.loads(CREDENTIALS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SeedError("The local demo credentials file is unreadable; inspect it locally.") from exc
    users = contents.get("users", [])
    if not isinstance(users, list):
        raise SeedError("The local demo credentials file has an invalid format.")
    return {user["email"]: user for user in users if isinstance(user, dict) and "email" in user}


def matching_user(api, email):
    rows = api.list("users/", {"search": email})
    matches = [row for row in rows if row.get("email", "").lower() == email.lower()]
    if len(matches) > 1:
        raise SeedError(f"More than one profile matched {email}.")
    return matches[0] if matches else None


def ensure_demo_user(api, definition, credentials):
    existing = matching_user(api, definition["email"])
    if existing:
        if existing.get("role") != definition["role"] or not existing.get("is_active"):
            raise SeedError(
                f"The existing demo profile for {definition['role']} is inactive or has a different role."
            )
        return existing

    password = secrets.token_urlsafe(32)
    created = api.create(
        "users/",
        {
            **definition,
            "is_active": True,
            "password": password,
        },
    )
    credentials[definition["email"]] = {
        "email": definition["email"],
        "role": definition["role"],
        "password": password,
    }
    save_demo_credentials(list(credentials.values()))
    return created


def ensure_record(api, path, params, search, field, expected, body):
    rows = api.list(path, {**params, "search": search})
    matches = [row for row in rows if row.get(field) == expected]
    if len(matches) > 1:
        raise SeedError(f"Multiple demo records matched {expected!r} in {path}.")
    return matches[0] if matches else api.create(path, body)


def ensure_assignment(api, vehicle, driver):
    rows = api.list(
        "assignments/",
        {"vehicle_id": str(vehicle["id"]), "driver_id": str(driver["id"])},
    )
    active = [
        row
        for row in rows
        if row.get("vehicle") == vehicle["id"]
        and row.get("driver") == driver["id"]
        and row.get("ended_at") is None
    ]
    if len(active) > 1:
        raise SeedError("More than one active demo assignment was returned.")
    if active:
        return active[0]
    return api.create(
        "assignments/",
        {
            "vehicle": vehicle["id"],
            "driver": driver["id"],
            "odometer_out_km": vehicle["odometer_km"],
            "notes": "Synthetic FleetCare demo assignment; not a real fleet record.",
        },
    )


def ensure_maintenance_workflow(api, vehicle, mechanic, today):
    title = "FCDEMO Preventive service workflow"
    rows = api.list("maintenance-requests/", {"search": title})
    matches = [row for row in rows if row.get("title") == title]
    if len(matches) > 1:
        raise SeedError("Multiple demo maintenance requests were found.")
    request = matches[0] if matches else api.create(
        "maintenance-requests/",
        {
            "vehicle": vehicle["id"],
            "title": title,
            "description": "Synthetic Indian demo record for validating the maintenance workflow.",
            "priority": "normal",
        },
    )
    request_id = request["id"]

    status_value = request["status"]
    if status_value == "submitted":
        request = api.action(f"maintenance-requests/{request_id}/approve/")
        status_value = request["status"]
    if status_value == "approved":
        request = api.action(
            f"maintenance-requests/{request_id}/assign/",
            {"assigned_mechanic": mechanic["id"]},
        )
        status_value = request["status"]
    if status_value == "assigned":
        request = api.action(f"maintenance-requests/{request_id}/start/")
        status_value = request["status"]
    if status_value == "in_progress":
        request = api.action(
            f"maintenance-requests/{request_id}/complete/",
            {
                "service_details": "Synthetic demo: engine oil and filter replaced; brakes inspected.",
                "completed_on": today.isoformat(),
                "odometer_km": max(vehicle["odometer_km"], 47250),
                "cost_amount": "3250.00",
                "currency": "INR",
            },
        )
        status_value = "completed"
    if status_value != "completed":
        raise SeedError(f"Demo maintenance request stopped in unexpected status {status_value!r}.")

    records = api.list("maintenance-records/", {"request_id": str(request_id)})
    if not any(row.get("request_id") == request_id for row in records):
        raise SeedError("The maintenance request completed without a visible maintenance record.")

    history = api.request(f"maintenance-requests/{request_id}/history/")
    expected_statuses = {"submitted", "approved", "assigned", "in_progress", "completed"}
    recorded_statuses = {row.get("to_status") for row in history or []}
    if not expected_statuses.issubset(recorded_statuses):
        raise SeedError("Maintenance status history is missing one or more workflow transitions.")
    return request


def parse_configuration():
    load_root_env()
    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    publishable_key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    api_base = os.getenv("FLEETCARE_API_BASE_URL", "http://localhost:8000/api/v1").rstrip("/")
    if not supabase_url or not publishable_key:
        raise SeedError("Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in the root .env file.")
    project_host = urlsplit(supabase_url).hostname or ""
    if not project_host.endswith(".supabase.co"):
        raise SeedError("SUPABASE_URL must identify a Supabase project on the supabase.co domain.")
    project_ref = project_host.removesuffix(".supabase.co")
    return supabase_url, publishable_key, api_base, project_ref


def run_seed(api, project_ref):
    admin_profile = api.request("users/me/")
    if admin_profile.get("role") != "admin" or not admin_profile.get("is_active"):
        raise SeedError("Sign in with an active FleetCare Admin account before seeding.")

    credentials = read_demo_credentials()
    users = {
        definition["role"]: ensure_demo_user(api, definition, credentials)
        for definition in DEMO_USERS
    }
    mechanic = users["mechanic"]

    vehicles = [
        ensure_record(
            api,
            "vehicles/",
            {},
            "GJ00FCDEMO01",
            "registration_number",
            "GJ00FCDEMO01",
            {
                "registration_number": "GJ00FCDEMO01",
                "make": "Tata Motors",
                "model": "Nexon Demo",
                "year": 2024,
                "vin": "FCDEMOINDIA0001",
                "odometer_km": 18450,
                "status": "active",
            },
        ),
        ensure_record(
            api,
            "vehicles/",
            {},
            "MH00FCDEMO02",
            "registration_number",
            "MH00FCDEMO02",
            {
                "registration_number": "MH00FCDEMO02",
                "make": "Mahindra",
                "model": "Bolero Demo",
                "year": 2023,
                "vin": "FCDEMOINDIA0002",
                "odometer_km": 47200,
                "status": "active",
            },
        ),
    ]

    drivers = [
        ensure_record(
            api,
            "drivers/",
            {},
            "DEMO-GJ-2026-001",
            "licence_number",
            "DEMO-GJ-2026-001",
            {
                "first_name": "Aarav",
                "last_name": "Patel",
                "licence_number": "DEMO-GJ-2026-001",
                "licence_expiry": "2030-12-10",
                "is_active": True,
            },
        ),
        ensure_record(
            api,
            "drivers/",
            {},
            "DEMO-MH-2026-002",
            "licence_number",
            "DEMO-MH-2026-002",
            {
                "first_name": "Meera",
                "last_name": "Nair",
                "licence_number": "DEMO-MH-2026-002",
                "licence_expiry": "2030-12-10",
                "is_active": True,
            },
        ),
    ]

    today = date.today()
    fuel = ensure_record(
        api,
        "fuel-records/",
        {"vehicle_id": str(vehicles[0]["id"]), "recorded_on": today.isoformat()},
        "FCDEMO Petrol",
        "fuel_type",
        "FCDEMO Petrol",
        {
            "vehicle": vehicles[0]["id"],
            "recorded_on": today.isoformat(),
            "odometer_km": max(vehicles[0]["odometer_km"], 18500),
            "quantity_litres": "35.000",
            "unit_price": "103.2500",
            "currency": "INR",
            "fuel_type": "FCDEMO Petrol",
        },
    )
    vehicles[0]["odometer_km"] = max(
        vehicles[0]["odometer_km"], fuel["odometer_km"]
    )
    assignment = ensure_assignment(api, vehicles[0], drivers[0])

    maintenance_request = ensure_maintenance_workflow(
        api, vehicles[1], mechanic, today
    )
    schedule_date = (today + timedelta(days=365)).isoformat()
    schedule = ensure_record(
        api,
        "service-schedules/",
        {"vehicle_id": str(vehicles[1]["id"])},
        "FCDEMO Scheduled service",
        "service_type",
        "FCDEMO Scheduled service",
        {
            "vehicle": vehicles[1]["id"],
            "service_type": "FCDEMO Scheduled service",
            "interval_km": 10000,
            "interval_months": 12,
            "next_due_km": max(vehicles[1]["odometer_km"], 47250) + 10000,
            "next_due_date": schedule_date,
            "notes": "Synthetic Indian demo schedule.",
        },
    )
    expense = ensure_record(
        api,
        "expenses/",
        {"vehicle_id": str(vehicles[1]["id"]), "incurred_on": today.isoformat()},
        "FCDEMO Indian fleet expense",
        "description",
        "FCDEMO Indian fleet expense",
        {
            "vehicle": vehicles[1]["id"],
            "incurred_on": today.isoformat(),
            "category": "toll",
            "description": "FCDEMO Indian fleet expense",
            "amount": "850.00",
            "currency": "INR",
        },
    )
    document = ensure_record(
        api,
        "vehicle-documents/",
        {"vehicle_id": str(vehicles[1]["id"]), "document_type": "insurance"},
        "FCDEMO-INS-2026-001",
        "reference",
        "FCDEMO-INS-2026-001",
        {
            "vehicle": vehicles[1]["id"],
            "document_type": "insurance",
            "reference": "FCDEMO-INS-2026-001",
            "expires_on": schedule_date,
            "notes": "Synthetic demo document reference; not a real policy.",
        },
    )

    profile_rows = api.list("users/")
    expected_profile_ids = {
        str(admin_profile["id"]),
        *(str(user["id"]) for user in users.values()),
    }
    if not expected_profile_ids.issubset({str(row["id"]) for row in profile_rows}):
        raise SeedError("One or more demo user profiles were not visible through the API.")

    verified = {
        "profiles": profile_rows,
        "vehicles": api.list("vehicles/", {"search": "FCDEMO"}),
        "drivers": api.list("drivers/", {"search": "DEMO-"}),
        "assignments": api.list(
            "assignments/",
            {"vehicle_id": str(vehicles[0]["id"]), "driver_id": str(drivers[0]["id"])},
        ),
        "maintenance_requests": api.list(
            "maintenance-requests/", {"search": "FCDEMO Preventive service workflow"}
        ),
        "maintenance_records": api.list(
            "maintenance-records/", {"request_id": str(maintenance_request["id"])}
        ),
        "service_schedules": api.list(
            "service-schedules/", {"vehicle_id": str(vehicles[1]["id"])}
        ),
        "fuel_records": api.list(
            "fuel-records/",
            {"vehicle_id": str(vehicles[0]["id"]), "recorded_on": today.isoformat()},
        ),
        "expenses": api.list(
            "expenses/",
            {"vehicle_id": str(vehicles[1]["id"]), "incurred_on": today.isoformat()},
        ),
        "vehicle_documents": api.list(
            "vehicle-documents/",
            {"vehicle_id": str(vehicles[1]["id"]), "document_type": "insurance"},
        ),
        "status_history": api.request(
            f"maintenance-requests/{maintenance_request['id']}/history/"
        ),
        "audit_logs": api.list(
            "audit-logs/", {"target_id": str(vehicles[0]["id"])}
        ),
    }
    checks = {
        "profiles": expected_profile_ids.issubset(
            {str(row.get("id")) for row in verified["profiles"]}
        ),
        "vehicles": {str(vehicle["id"]) for vehicle in vehicles}.issubset(
            {str(row.get("id")) for row in verified["vehicles"]}
        ),
        "drivers": {str(driver["id"]) for driver in drivers}.issubset(
            {str(row.get("id")) for row in verified["drivers"]}
        ),
        "assignments": str(assignment["id"])
        in {str(row.get("id")) for row in verified["assignments"]},
        "maintenance_requests": str(maintenance_request["id"])
        in {str(row.get("id")) for row in verified["maintenance_requests"]},
        "maintenance_records": any(
            str(row.get("request_id")) == str(maintenance_request["id"])
            for row in verified["maintenance_records"]
        ),
        "service_schedules": str(schedule["id"])
        in {str(row.get("id")) for row in verified["service_schedules"]},
        "fuel_records": str(fuel["id"])
        in {str(row.get("id")) for row in verified["fuel_records"]},
        "expenses": str(expense["id"])
        in {str(row.get("id")) for row in verified["expenses"]},
        "vehicle_documents": str(document["id"])
        in {str(row.get("id")) for row in verified["vehicle_documents"]},
        "status_history": {
            "submitted",
            "approved",
            "assigned",
            "in_progress",
            "completed",
        }.issubset(
            {row.get("to_status") for row in verified["status_history"]}
        ),
        "audit_logs": bool(verified["audit_logs"]),
    }
    if not all(checks.values()):
        raise SeedError("One or more seeded tables did not return the expected records.")

    api.request("dashboard/summary/")
    api.request("reports/costs/")
    print(f"Seed complete for Supabase project {project_ref}.")
    print("Verified: profiles, vehicles, drivers, assignments, maintenance requests/records/history,")
    print("service schedules, fuel, expenses, vehicle documents, audit logs, dashboard, and cost report.")
    print(f"Created/reused IDs: vehicle={vehicles[0]['id']},{vehicles[1]['id']};")
    print(f"driver={drivers[0]['id']},{drivers[1]['id']}; assignment={assignment['id']};")
    print(f"maintenance_request={maintenance_request['id']}; schedule={schedule['id']};")
    print(f"fuel={fuel['id']}; expense={expense['id']}; document={document['id']}.")
    if CREDENTIALS_FILE.exists():
        print(f"Generated demo-user credentials are stored locally at {CREDENTIALS_FILE}.")


def main():
    parser = argparse.ArgumentParser(
        description="Create and verify a synthetic Indian FleetCare demo dataset."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Perform live Supabase writes. Without this flag, only show the plan.",
    )
    arguments = parser.parse_args()

    try:
        supabase_url, publishable_key, api_base, project_ref = parse_configuration()
        if not arguments.apply:
            print("Dry run only; no network requests or database changes were made.")
            print(f"Configured Supabase project ref: {project_ref}")
            print("Plan: sign in as Admin; create missing demo roles with strong random passwords;")
            print("seed linked Indian sample records in INR; verify each API table and workflow.")
            print(f"Credentials file, created only for new demo users: {CREDENTIALS_FILE}")
            print("Run with --apply after the initial Admin account is created and promoted.")
            return 0

        print(f"Target Supabase project: {project_ref}")
        if input("Type the project ref to confirm the live target: ").strip() != project_ref:
            raise SeedError("Project confirmation did not match; no records were written.")
        if input("Type SEED to create persistent demo users and records: ").strip() != "SEED":
            raise SeedError("Live seeding was not confirmed; no records were written.")

        admin_email = input("FleetCare Admin email: ").strip().lower()
        admin_password = getpass.getpass("FleetCare Admin password (input is hidden): ")
        if not admin_email or not admin_password:
            raise SeedError("An Admin email and password are required for sign-in.")

        token = sign_in(supabase_url, publishable_key, admin_email, admin_password)
        api = FleetCareAPI(api_base, token)
        run_seed(api, project_ref)
        return 0
    except SeedError as exc:
        print(f"Seeder stopped: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nSeeder cancelled.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
