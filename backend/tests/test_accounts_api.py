from unittest.mock import Mock

import pytest
from rest_framework.test import APIClient


def test_supabase_authentication_loads_profile_for_bearer_token(monkeypatch):
    client = Mock()
    client.get_auth_user.return_value = {"id": "00000000-0000-4000-8000-000000000001"}
    client.get_profile.return_value = {
        "id": "00000000-0000-4000-8000-000000000001",
        "email": "viewer@fleetcare.test",
        "first_name": "A",
        "last_name": "Viewer",
        "role": "viewer",
        "is_active": True,
    }
    monkeypatch.setattr("apps.accounts.authentication.SupabaseClient", lambda: client)

    response = APIClient().get(
        "/api/v1/users/me/", HTTP_AUTHORIZATION="Bearer valid-access-token"
    )

    assert response.status_code == 200
    assert response.data["email"] == "viewer@fleetcare.test"
    client.get_auth_user.assert_called_once_with("valid-access-token")
    client.get_profile.assert_called_once_with(
        "valid-access-token", "00000000-0000-4000-8000-000000000001"
    )


@pytest.mark.parametrize(
    ("profile", "expected_status"),
    [
        (None, 401),
        ({"is_active": False, "role": "viewer"}, 401),
        ({"is_active": True, "role": "unknown"}, 401),
    ],
)
def test_supabase_authentication_rejects_missing_inactive_or_invalid_profiles(
    monkeypatch, profile, expected_status
):
    client = Mock()
    client.get_auth_user.return_value = {"id": "00000000-0000-4000-8000-000000000001"}
    client.get_profile.return_value = profile
    monkeypatch.setattr("apps.accounts.authentication.SupabaseClient", lambda: client)

    response = APIClient().get(
        "/api/v1/users/me/", HTTP_AUTHORIZATION="Bearer valid-access-token"
    )

    assert response.status_code == expected_status


def test_user_management_is_admin_only_and_password_is_required(
    api_client, manager, admin
):
    api_client.force_authenticate(manager)
    forbidden = api_client.get("/api/v1/users/")

    api_client.force_authenticate(admin)
    missing_password = api_client.post(
        "/api/v1/users/",
        {"email": "new-mechanic@fleetcare.test", "role": "mechanic"},
        format="json",
    )

    assert forbidden.status_code == 403
    assert missing_password.status_code == 400


def test_manager_can_search_active_mechanics(api_client, manager, monkeypatch):
    supabase = Mock()
    mechanic_id = "00000000-0000-4000-8000-000000000004"
    supabase.select.return_value = (
        [
            {
                "id": mechanic_id,
                "email": "lee@fleetcare.test",
                "first_name": "Lee",
                "last_name": "Mechanic",
            }
        ],
        {"content-range": "0-0/1"},
    )
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(manager, token="manager-access-token")

    response = api_client.get("/api/v1/mechanics/?search=lee&page_size=20")

    assert response.status_code == 200
    assert response.data["results"] == [
        {
            "id": mechanic_id,
            "email": "lee@fleetcare.test",
            "first_name": "Lee",
            "last_name": "Mechanic",
        }
    ]
    assert supabase.select.call_args.args[:2] == (
        "manager-access-token",
        "profiles",
    )
    params = supabase.select.call_args.args[2]
    assert params["role"] == "eq.mechanic"
    assert params["is_active"] == "eq.true"
    assert params["or"] == (
        "(email.ilike.*lee*,first_name.ilike.*lee*,last_name.ilike.*lee*)"
    )


def test_non_managers_cannot_search_mechanics(api_client, viewer, monkeypatch):
    supabase = Mock()
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(viewer)

    response = api_client.get("/api/v1/mechanics/")

    assert response.status_code == 403
    supabase.select.assert_not_called()


def test_admin_user_creation_keeps_profile_update_under_actor_token(
    api_client, admin, monkeypatch
):
    supabase = Mock()
    supabase.admin_create_user.return_value = {
        "id": "00000000-0000-4000-8000-000000000005"
    }
    supabase.request.return_value = [
        {
            "id": "00000000-0000-4000-8000-000000000005",
            "email": "new-mechanic@fleetcare.test",
            "first_name": "",
            "last_name": "",
            "role": "mechanic",
            "is_active": True,
        }
    ]
    monkeypatch.setattr("apps.common.views.SupabaseClient", lambda: supabase)
    api_client.force_authenticate(admin, token="admin-user-token")

    response = api_client.post(
        "/api/v1/users/",
        {
            "email": "New-Mechanic@FleetCare.test",
            "role": "mechanic",
            "password": "Mechanic-password-123",
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.data["email"] == "new-mechanic@fleetcare.test"
    assert "password" not in response.data
    call = supabase.request.call_args
    assert call.kwargs["access_token"] == "admin-user-token"
    assert call.kwargs.get("admin", False) is False


def test_current_user_returns_supabase_profile(api_client, viewer):
    api_client.force_authenticate(viewer)

    response = api_client.get("/api/v1/users/me/")

    assert response.status_code == 200
    assert response.data == {
        "id": viewer.id,
        "email": viewer.email,
        "first_name": viewer.first_name,
        "last_name": viewer.last_name,
        "role": "viewer",
        "is_active": True,
    }
