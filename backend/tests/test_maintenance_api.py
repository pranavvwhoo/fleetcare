from datetime import timedelta
from unittest.mock import Mock

from django.utils import timezone

from apps.common.supabase import SupabaseAPIError


def test_rejection_requires_a_reason_and_passes_valid_reason_to_data_api(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    supabase.update.return_value = [
        {
            "id": 31,
            "vehicle_id": 8,
            "requester_id": manager.id,
            "assigned_mechanic_id": None,
            "title": "Engine noise",
            "description": "Investigate the engine noise.",
            "priority": "normal",
            "status": "rejected",
            "closure_reason": "Out of scope",
        }
    ]
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    missing_reason = api_client.post(
        "/api/v1/maintenance-requests/31/reject/", {"reason": " "}, format="json"
    )
    rejected = api_client.post(
        "/api/v1/maintenance-requests/31/reject/",
        {"reason": "Out of scope"},
        format="json",
    )

    assert missing_reason.status_code == 400
    assert rejected.status_code == 200
    supabase.update.assert_called_once_with(
        "user-access-token",
        "maintenance_requests",
        {"id": "eq.31"},
        {"status": "rejected", "closure_reason": "Out of scope"},
    )


def test_viewer_cannot_start_work(api_client, viewer, monkeypatch):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(viewer)

    response = api_client.post("/api/v1/maintenance-requests/31/start/", {}, format="json")

    assert response.status_code == 403
    supabase.update.assert_not_called()


def test_completion_rejects_future_dates_before_supabase_call(api_client, mechanic, monkeypatch):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(mechanic)

    response = api_client.post(
        "/api/v1/maintenance-requests/31/complete/",
        {
            "service_details": "Replace brake pads.",
            "completed_on": (timezone.localdate() + timedelta(days=1)).isoformat(),
            "odometer_km": 100,
            "cost_amount": "125.50",
            "currency": "usd",
        },
        format="json",
    )

    assert response.status_code == 400
    supabase.rpc.assert_not_called()


def test_unassigned_mechanic_cannot_complete_work(api_client, mechanic, monkeypatch):
    supabase = Mock()
    supabase.rpc.side_effect = SupabaseAPIError(403, "Mechanics can complete only work assigned to them.")
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(mechanic)

    response = api_client.post(
        "/api/v1/maintenance-requests/31/complete/",
        {
            "service_details": "Replace brake pads.",
            "completed_on": timezone.localdate().isoformat(),
            "odometer_km": 100,
            "cost_amount": "125.50",
            "currency": "usd",
        },
        format="json",
    )

    assert response.status_code == 403
    supabase.rpc.assert_called_once()


def test_manager_can_schedule_future_maintenance_with_timezone(
    api_client, manager, monkeypatch
):
    scheduled_at = (timezone.now() + timedelta(days=2)).replace(microsecond=0)
    supabase = Mock()
    supabase.rpc.return_value = {
        "id": 31,
        "vehicle_id": 8,
        "requester_id": manager.id,
        "assigned_mechanic_id": None,
        "title": "Engine noise",
        "description": "Investigate the engine noise.",
        "priority": "normal",
        "status": "approved",
        "closure_reason": "",
        "scheduled_at": scheduled_at.isoformat(),
    }
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.post(
        "/api/v1/maintenance-requests/31/schedule/",
        {"scheduled_at": scheduled_at.isoformat()},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["scheduled_at"] is not None
    supabase.rpc.assert_called_once()
    assert supabase.rpc.call_args.args[:2] == (
        "user-access-token",
        "schedule_fleetcare_maintenance",
    )
    assert supabase.rpc.call_args.args[2]["p_request_id"] == 31
    assert supabase.rpc.call_args.args[2]["p_scheduled_at"] == scheduled_at


def test_maintenance_list_includes_vehicle_code_and_assigned_mechanic_name(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    supabase.select.return_value = [
        {
            "id": 31,
            "vehicle_id": 8,
            "vehicle": {
                "vehicle_code": "FC-ABCD",
                "registration_number": "KA01AB1234",
            },
            "requester_id": manager.id,
            "assigned_mechanic_id": "00000000-0000-4000-8000-000000000004",
            "assigned_mechanic": {
                "first_name": "Asha",
                "last_name": "Shah",
            },
            "title": "Brake inspection",
            "description": "Inspect the brakes.",
            "priority": "high",
            "status": "assigned",
            "closure_reason": "",
            "scheduled_at": None,
            "created_at": "2026-12-10T08:00:00Z",
            "updated_at": "2026-12-10T08:00:00Z",
        }
    ]
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.get("/api/v1/maintenance-requests/")

    assert response.status_code == 200
    result = response.data["results"][0]
    assert result["vehicle_code"] == "FC-ABCD"
    assert result["vehicle_registration"] == "KA01AB1234"
    assert result["mechanic_name"] == "Asha Shah"
    query = supabase.select.call_args.args[2]
    assert "vehicle:vehicles!maintenance_requests_vehicle_id_fkey" in query["select"]
    assert "assigned_mechanic:profiles!maintenance_requests_assigned_mechanic_id_fkey" in query["select"]


def test_schedule_requires_future_timezone_aware_time(api_client, manager, monkeypatch):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager)

    missing_timezone = api_client.post(
        "/api/v1/maintenance-requests/31/schedule/",
        {"scheduled_at": "2035-01-02T10:00:00"},
        format="json",
    )
    past_time = api_client.post(
        "/api/v1/maintenance-requests/31/schedule/",
        {"scheduled_at": (timezone.now() - timedelta(days=1)).isoformat()},
        format="json",
    )

    assert missing_timezone.status_code == 400
    assert past_time.status_code == 400
    supabase.rpc.assert_not_called()


def test_mechanic_cannot_schedule_maintenance(api_client, mechanic, monkeypatch):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(mechanic)

    response = api_client.post(
        "/api/v1/maintenance-requests/31/schedule/",
        {"scheduled_at": (timezone.now() + timedelta(days=1)).isoformat()},
        format="json",
    )

    assert response.status_code == 403
    supabase.rpc.assert_not_called()
