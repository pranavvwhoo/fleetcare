from unittest.mock import Mock

from apps.common.supabase import SupabaseAPIError


def test_vehicle_registration_is_normalized_before_supabase_insert(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    supabase.insert.return_value = [
        {
            "id": 12,
            "vehicle_code": "FC-5EF2A01B6588443D9D4A6AF7C2C0853A",
            "registration_number": "FC-100",
            "make": "Example",
            "model": "Van",
            "year": 2022,
            "vin": "",
            "odometer_km": 0,
            "status": "active",
        }
    ]
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.post(
        "/api/v1/vehicles/",
        {
            "vehicle_code": "FC-CLIENT-CHOICE",
            "registration_number": " fc-100 ",
            "make": "Example",
            "model": "Van",
            "year": 2022,
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.data["vehicle_code"] == "FC-5EF2A01B6588443D9D4A6AF7C2C0853A"
    assert response.data["registration_number"] == "FC-100"
    supabase.insert.assert_called_once_with(
        "user-access-token",
        "vehicles",
        [
            {
                "registration_number": "FC-100",
                "make": "Example",
                "model": "Van",
                "year": 2022,
            }
        ],
    )


def test_vehicle_search_includes_generated_tracking_code(api_client, manager, monkeypatch):
    supabase = Mock()
    supabase.select.return_value = (
        [
            {
                "id": 12,
                "vehicle_code": "FC-5EF2A01B6588443D9D4A6AF7C2C0853A",
                "registration_number": "FC-100",
                "make": "Example",
                "model": "Van",
                "year": 2022,
                "vin": "",
                "odometer_km": 0,
                "status": "active",
            }
        ],
        {"Content-Range": "0-0/1"},
    )
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.get("/api/v1/vehicles/?search=FC-5EF2")

    assert response.status_code == 200
    assert response.data["results"][0]["vehicle_code"] == "FC-5EF2A01B6588443D9D4A6AF7C2C0853A"
    params = supabase.select.call_args.args[2]
    assert "vehicle_code.ilike.*FC-5EF2*" in params["or"]


def test_vehicle_include_inactive_filter_excludes_retired(api_client, manager, monkeypatch):
    supabase = Mock()
    supabase.select.return_value = ([], {"Content-Range": "*/0"})
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.get("/api/v1/vehicles/?include_inactive=true")

    assert response.status_code == 200
    assert supabase.select.call_args.args[2]["status"] == "neq.retired"


def test_viewer_cannot_create_vehicle(api_client, viewer, monkeypatch):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(viewer)

    response = api_client.post(
        "/api/v1/vehicles/",
        {"registration_number": "FC-200", "make": "Example", "model": "Van", "year": 2022},
        format="json",
    )

    assert response.status_code == 403
    supabase.insert.assert_not_called()


def test_unique_registration_conflict_is_returned_as_validation_error(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    supabase.insert.side_effect = SupabaseAPIError(409, "Registration number already exists.")
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager)

    response = api_client.post(
        "/api/v1/vehicles/",
        {"registration_number": "FC-100", "make": "Example", "model": "Van", "year": 2022},
        format="json",
    )

    assert response.status_code == 400
    assert str(response.data["detail"]) == "Registration number already exists."


def test_assignment_creation_uses_transactional_supabase_rpc(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    supabase.rpc.return_value = {
        "id": 17,
        "vehicle_id": 8,
        "driver_id": 9,
        "assigned_by": manager.id,
        "started_at": "2026-01-05T10:00:00Z",
        "ended_at": None,
        "odometer_out_km": 100,
        "odometer_in_km": None,
        "notes": "",
        "created_at": "2026-01-05T10:00:00Z",
    }
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.post(
        "/api/v1/assignments/",
        {"vehicle": 8, "driver": 9, "odometer_out_km": 100},
        format="json",
    )

    assert response.status_code == 201
    assert response.data["id"] == 17
    args = supabase.rpc.call_args.args
    assert args[:2] == ("user-access-token", "create_fleetcare_assignment")
    assert args[2]["p_vehicle_id"] == 8
    assert args[2]["p_driver_id"] == 9
    assert args[2]["p_odometer_out_km"] == 100


def test_assignment_list_includes_vehicle_tracking_code_and_driver_name(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    supabase.select.return_value = (
        [
            {
                "id": 17,
                "vehicle_id": 8,
                "driver_id": 9,
                "assigned_by": manager.id,
                "started_at": "2026-01-05T10:00:00Z",
                "ended_at": None,
                "odometer_out_km": 100,
                "odometer_in_km": None,
                "notes": "",
                "created_at": "2026-01-05T10:00:00Z",
                "vehicle": {
                    "id": 8,
                    "vehicle_code": "FC-5EF2A01B6588443D9D4A6AF7C2C0853A",
                    "registration_number": "FC-100",
                },
                "driver": {"id": 9, "first_name": "Asha", "last_name": "Shah"},
            }
        ],
        {"Content-Range": "0-0/1"},
    )
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.get("/api/v1/assignments/")

    assert response.status_code == 200
    result = response.data["results"][0]
    assert result["vehicle_code"] == "FC-5EF2A01B6588443D9D4A6AF7C2C0853A"
    assert result["vehicle_registration"] == "FC-100"
    assert result["driver_name"] == "Asha Shah"
    assert "vehicle:vehicles" in supabase.select.call_args.args[2]["select"]
