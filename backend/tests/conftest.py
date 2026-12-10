import pytest
from rest_framework.test import APIClient

from apps.accounts.authentication import SupabasePrincipal


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def manager():
    return SupabasePrincipal(
        id="00000000-0000-4000-8000-000000000001",
        email="manager@fleetcare.test",
        first_name="Fleet",
        last_name="Manager",
        role="fleet_manager",
    )


@pytest.fixture
def admin():
    return SupabasePrincipal(
        id="00000000-0000-4000-8000-000000000002",
        email="admin@fleetcare.test",
        first_name="Fleet",
        last_name="Admin",
        role="admin",
    )


@pytest.fixture
def viewer():
    return SupabasePrincipal(
        id="00000000-0000-4000-8000-000000000003",
        email="viewer@fleetcare.test",
        first_name="Fleet",
        last_name="Viewer",
        role="viewer",
    )


@pytest.fixture
def mechanic():
    return SupabasePrincipal(
        id="00000000-0000-4000-8000-000000000004",
        email="mechanic@fleetcare.test",
        first_name="Fleet",
        last_name="Mechanic",
        role="mechanic",
    )
