from datetime import date
from decimal import Decimal
from unittest.mock import Mock


def test_service_schedule_list_includes_vehicle_tracking_id(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    supabase.select.return_value = [
        {
            "id": 31,
            "vehicle_id": 8,
            "vehicle": {"vehicle_code": "FC-5EF2A01B6588443D9D4A6AF7C2C0853A"},
            "service_type": "Oil change",
            "interval_km": 10000,
            "interval_months": None,
            "next_due_km": 25000,
            "next_due_date": None,
            "is_active": True,
            "notes": "",
            "created_at": "2026-01-05T10:00:00Z",
            "updated_at": "2026-01-05T10:00:00Z",
        }
    ]
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.get("/api/v1/service-schedules/")

    assert response.status_code == 200
    result = response.data["results"][0]
    assert result["vehicle"] == 8
    assert result["vehicle_code"] == "FC-5EF2A01B6588443D9D4A6AF7C2C0853A"
    assert "vehicle:vehicles!" in supabase.select.call_args.args[2]["select"]


def test_fuel_and_expense_lists_include_vehicle_tracking_id(
    api_client, manager, monkeypatch
):
    vehicle = {"vehicle_code": "FC-5EF2A01B6588443D9D4A6AF7C2C0853A"}
    supabase = Mock()
    supabase.select.side_effect = [
        [
            {
                "id": 41,
                "vehicle_id": 8,
                "vehicle": vehicle,
                "recorded_by": manager.id,
                "recorded_on": "2026-01-05",
                "odometer_km": 18500,
                "quantity_litres": Decimal("20.000"),
                "unit_price": Decimal("1.5000"),
                "currency": "INR",
                "fuel_type": "diesel",
                "created_at": "2026-01-05T10:00:00Z",
            }
        ],
        [
            {
                "id": 51,
                "vehicle_id": 8,
                "vehicle": vehicle,
                "recorded_by": manager.id,
                "incurred_on": "2026-01-06",
                "category": "repair",
                "description": "Brake pads",
                "amount": Decimal("2500.00"),
                "currency": "INR",
                "created_at": "2026-01-06T10:00:00Z",
            }
        ],
    ]
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    fuel_response = api_client.get("/api/v1/fuel-records/")
    expense_response = api_client.get("/api/v1/expenses/")

    assert fuel_response.status_code == 200
    assert fuel_response.data["results"][0]["vehicle"] == 8
    assert fuel_response.data["results"][0]["vehicle_code"] == vehicle["vehicle_code"]
    assert expense_response.status_code == 200
    assert expense_response.data["results"][0]["vehicle"] == 8
    assert expense_response.data["results"][0]["vehicle_code"] == vehicle["vehicle_code"]
    assert "vehicle:vehicles!" in supabase.select.call_args_list[0].args[2]["select"]
    assert "vehicle:vehicles!" in supabase.select.call_args_list[1].args[2]["select"]


def test_fuel_and_expense_lists_include_vehicle_tracking_id(
    api_client, manager, monkeypatch
):
    vehicle = {"vehicle_code": "FC-5EF2A01B6588443D9D4A6AF7C2C0853A"}
    supabase = Mock()
    supabase.select.side_effect = [
        [
            {
                "id": 41,
                "vehicle_id": 8,
                "vehicle": vehicle,
                "recorded_by": manager.id,
                "recorded_on": "2026-01-05",
                "odometer_km": 18500,
                "quantity_litres": Decimal("20.000"),
                "unit_price": Decimal("1.5000"),
                "currency": "INR",
                "fuel_type": "diesel",
                "created_at": "2026-01-05T10:00:00Z",
            }
        ],
        [
            {
                "id": 51,
                "vehicle_id": 8,
                "vehicle": vehicle,
                "recorded_by": manager.id,
                "incurred_on": "2026-01-06",
                "category": "repair",
                "description": "Brake pads",
                "amount": Decimal("2500.00"),
                "currency": "INR",
                "created_at": "2026-01-06T10:00:00Z",
            }
        ],
    ]
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    fuel_response = api_client.get("/api/v1/fuel-records/")
    expense_response = api_client.get("/api/v1/expenses/")

    assert fuel_response.status_code == 200
    assert fuel_response.data["results"][0]["vehicle"] == 8
    assert fuel_response.data["results"][0]["vehicle_code"] == vehicle["vehicle_code"]
    assert expense_response.status_code == 200
    assert expense_response.data["results"][0]["vehicle"] == 8
    assert expense_response.data["results"][0]["vehicle_code"] == vehicle["vehicle_code"]
    assert "vehicle:vehicles!" in supabase.select.call_args_list[0].args[2]["select"]
    assert "vehicle:vehicles!" in supabase.select.call_args_list[1].args[2]["select"]


def test_fuel_record_requires_positive_quantity(api_client, manager, monkeypatch):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager)

    response = api_client.post(
        "/api/v1/fuel-records/",
        {
            "vehicle": 8,
            "recorded_on": date(2026, 1, 5),
            "odometer_km": 120,
            "quantity_litres": "0",
            "unit_price": "1.5000",
            "currency": "USD",
        },
        format="json",
    )

    assert response.status_code == 400
    supabase.insert.assert_not_called()


def test_fuel_record_uses_authenticated_actor_and_normalized_currency(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    supabase.insert.return_value = [
        {
            "id": 21,
            "vehicle_id": 8,
            "recorded_by": manager.id,
            "recorded_on": "2026-01-05",
            "odometer_km": 120,
            "quantity_litres": Decimal("10.000"),
            "unit_price": Decimal("1.5000"),
            "currency": "USD",
            "fuel_type": "",
            "created_at": "2026-01-05T10:00:00Z",
        }
    ]
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.post(
        "/api/v1/fuel-records/",
        {
            "vehicle": 8,
            "recorded_on": "2026-01-05",
            "odometer_km": 120,
            "quantity_litres": "10.000",
            "unit_price": "1.5000",
            "currency": "usd",
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.data["currency"] == "USD"
    supabase.insert.assert_called_once_with(
        "user-access-token",
        "fuel_records",
        [
            {
                "vehicle_id": 8,
                "recorded_by": manager.id,
                "recorded_on": date(2026, 1, 5),
                "odometer_km": 120,
                "quantity_litres": Decimal("10.000"),
                "unit_price": Decimal("1.5000"),
                "currency": "USD",
            }
        ],
    )


def test_cost_report_validates_date_range_before_rpc(api_client, viewer, monkeypatch):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(viewer)

    response = api_client.get(
        "/api/v1/reports/costs/?start=2026-02-01&end=2026-01-01"
    )

    assert response.status_code == 400
    supabase.rpc.assert_not_called()


def test_report_overview_returns_all_report_sections(api_client, viewer, monkeypatch):
    supabase = Mock()
    supabase.rpc.return_value = {
        "costs": [{"currency": "INR", "total": 120.5}],
        "maintenance": {
            "total_requests": 2,
            "by_status": [{"status": "approved", "count": 2}],
            "completed_costs": [{"currency": "INR", "total": 120.5}],
        },
        "fleet": {
            "vehicles": {"total": 3, "active": 2, "inactive": 1, "retired": 0},
            "assignments": {
                "total": 4,
                "active": 1,
                "started_in_period": 2,
                "ended_in_period": 1,
            },
        },
        "fuel": [{"currency": "INR", "fill_count": 1, "litres": 10, "total": 100}],
        "compliance": {
            "overdue_schedules": 1,
            "due_soon_schedules": 2,
            "expired_documents": 0,
            "expiring_documents": 1,
        },
    }
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(viewer, token="user-access-token")

    response = api_client.get(
        "/api/v1/reports/overview/?start=2026-01-01&end=2026-01-31"
    )

    assert response.status_code == 200
    assert response.data["maintenance"]["total_requests"] == 2
    assert response.data["fuel"][0]["fill_count"] == 1
    supabase.rpc.assert_called_once_with(
        "user-access-token",
        "fleetcare_report_overview",
        {"p_start": "2026-01-01", "p_end": "2026-01-31"},
    )


def test_report_overview_rejects_invalid_date_range_before_rpc(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager)

    response = api_client.get(
        "/api/v1/reports/overview/?start=2026-02-01&end=2026-01-01"
    )

    assert response.status_code == 400
    supabase.rpc.assert_not_called()


def test_mechanic_cannot_view_fleet_reports(api_client, mechanic, monkeypatch):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(mechanic)

    response = api_client.get("/api/v1/reports/overview/")

    assert response.status_code == 403
    supabase.rpc.assert_not_called()


def test_calendar_includes_scheduled_requests_and_service_due_dates(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    supabase.select.side_effect = [
        (
            [
                {
                    "id": 31,
                    "title": "Brake inspection",
                    "status": "approved",
                    "priority": "high",
                    "scheduled_at": "2026-04-04T06:30:00+00:00",
                    "vehicle": {
                        "id": 8,
                        "vehicle_code": "FC-ABCD",
                        "registration_number": "KA01AB1234",
                    },
                }
            ],
            {"Content-Range": "0-0/1"},
        ),
        (
            [
                {
                    "id": 12,
                    "service_type": "Oil change",
                    "next_due_date": "2026-04-05",
                    "vehicle": {
                        "id": 8,
                        "vehicle_code": "FC-ABCD",
                        "registration_number": "KA01AB1234",
                    },
                }
            ],
            {"Content-Range": "0-0/1"},
        ),
    ]
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="user-access-token")

    response = api_client.get(
        "/api/v1/maintenance-calendar/events/?start=2026-04-01&end=2026-04-30"
    )

    assert response.status_code == 200
    assert [event["kind"] for event in response.data["events"]] == [
        "maintenance",
        "service_due",
    ]
    assert response.data["events"][0]["vehicle_label"] == "FC-ABCD · KA01AB1234"
    assert supabase.select.call_count == 2
    assert "+05:30" in supabase.select.call_args_list[0].args[2]["and"]


def test_calendar_rejects_invalid_or_unbounded_date_ranges(
    api_client, manager, monkeypatch
):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager)

    missing_range = api_client.get("/api/v1/maintenance-calendar/events/")
    reversed_range = api_client.get(
        "/api/v1/maintenance-calendar/events/?start=2026-05-01&end=2026-04-01"
    )
    excessive_range = api_client.get(
        "/api/v1/maintenance-calendar/events/?start=2026-01-01&end=2026-06-01"
    )

    assert missing_range.status_code == 400
    assert reversed_range.status_code == 400
    assert excessive_range.status_code == 400
    supabase.select.assert_not_called()
