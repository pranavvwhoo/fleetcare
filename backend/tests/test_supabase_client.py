from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from apps.common.supabase import SupabaseAPIError, SupabaseClient


def test_user_data_requests_forward_publishable_key_and_user_token():
    response = MagicMock()
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    response.read.return_value = b"[]"
    response.headers.items.return_value = []
    client = SupabaseClient(
        url="https://project.supabase.co",
        publishable_key="sb_publishable_public",
        secret_key="sb_secret_private",
    )

    with patch("apps.common.supabase.urlopen", return_value=response) as urlopen:
        client.select("user-access-token", "vehicles")

    request = urlopen.call_args.args[0]
    assert request.get_header("Apikey") == "sb_publishable_public"
    assert request.get_header("Authorization") == "Bearer user-access-token"
    assert "secret" not in request.get_header("Authorization")


def test_admin_auth_requests_use_secret_key_not_publishable_key():
    response = MagicMock()
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    response.read.return_value = b'{"id":"user-id"}'
    response.headers.items.return_value = []
    client = SupabaseClient(
        url="https://project.supabase.co",
        publishable_key="sb_publishable_public",
        secret_key="sb_secret_private",
    )

    with patch("apps.common.supabase.urlopen", return_value=response) as urlopen:
        client.admin_create_user("person@example.test", "a-strong-password")

    request = urlopen.call_args.args[0]
    assert request.get_header("Apikey") == "sb_secret_private"
    assert request.get_header("Authorization") is None
    assert request.get_header("Apikey") != "sb_publishable_public"


def test_request_serializes_dates_and_decimals_without_float_conversion():
    response = MagicMock()
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    response.read.return_value = b"[]"
    client = SupabaseClient(
        url="https://project.supabase.co",
        publishable_key="sb_publishable_public",
    )

    with patch("apps.common.supabase.urlopen", return_value=response) as urlopen:
        client.request(
            "POST",
            "/rest/v1/fuel_records",
            access_token="user-access-token",
            body={"recorded_on": date(2026, 1, 5), "unit_price": Decimal("1.5000")},
        )

    request = urlopen.call_args.args[0]
    assert request.data == b'{"recorded_on": "2026-01-05", "unit_price": "1.5000"}'


def test_missing_supabase_configuration_is_reported_as_service_unavailable():
    client = SupabaseClient(url="", publishable_key="")

    with pytest.raises(SupabaseAPIError) as error:
        client.select("user-access-token", "vehicles")

    assert error.value.status_code == 503
    assert "SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY" in error.value.message
