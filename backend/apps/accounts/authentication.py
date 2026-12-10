from dataclasses import dataclass

from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import APIException, AuthenticationFailed

from apps.common.supabase import SupabaseAPIError, SupabaseClient


@dataclass(frozen=True)
class SupabasePrincipal:
    id: str
    email: str
    first_name: str
    last_name: str
    role: str
    is_active: bool = True

    @property
    def pk(self):
        return self.id

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False


class SupabaseUnavailable(APIException):
    status_code = 503
    default_detail = "Authentication provider is temporarily unavailable."
    default_code = "supabase_unavailable"


class SupabaseAuthentication(BaseAuthentication):
    keyword = b"bearer"

    def __init__(self, client=None):
        self.client = client or SupabaseClient()

    def authenticate(self, request):
        authorization = get_authorization_header(request).split()
        if not authorization:
            return None
        if len(authorization) != 2 or authorization[0].lower() != self.keyword:
            raise AuthenticationFailed("Use a Bearer access token.")

        token = authorization[1].decode("utf-8")
        try:
            auth_user = self.client.get_auth_user(token)
            profile = self.client.get_profile(token, auth_user.get("id", ""))
        except SupabaseAPIError as exc:
            if exc.status_code in {401, 403}:
                raise AuthenticationFailed("The Supabase access token is invalid or expired.") from exc
            raise SupabaseUnavailable() from exc

        if not profile or not profile.get("is_active", False):
            raise AuthenticationFailed("This FleetCare account is inactive or has no profile.")
        if profile.get("role") not in {"admin", "fleet_manager", "mechanic", "viewer"}:
            raise AuthenticationFailed("The FleetCare account has an invalid role.")

        principal = SupabasePrincipal(
            id=profile["id"],
            email=profile.get("email") or auth_user.get("email", ""),
            first_name=profile.get("first_name", ""),
            last_name=profile.get("last_name", ""),
            role=profile["role"],
        )
        return principal, token

    def authenticate_header(self, request):
        return "Bearer"
