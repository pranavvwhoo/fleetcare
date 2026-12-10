from datetime import date, datetime
from decimal import Decimal
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import UUID

from django.conf import settings


class SupabaseAPIError(Exception):
    def __init__(self, status_code, message):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


class SupabaseClient:
    def __init__(self, url=None, publishable_key=None, secret_key=None, timeout=10):
        self.url = (url if url is not None else settings.SUPABASE_URL).rstrip("/")
        self.publishable_key = (
            publishable_key if publishable_key is not None else settings.SUPABASE_PUBLISHABLE_KEY
        )
        self.secret_key = secret_key if secret_key is not None else settings.SUPABASE_SECRET_KEY
        self.timeout = timeout

    def request(
        self,
        method,
        path,
        *,
        access_token=None,
        body=None,
        params=None,
        prefer=None,
        admin=False,
        return_headers=False,
    ):
        api_key = self.secret_key if admin else self.publishable_key
        if not self.url or not api_key:
            missing = "SUPABASE_SECRET_KEY" if admin else "SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY"
            raise SupabaseAPIError(503, f"Configure {missing} before calling Supabase.")

        query_string = f"?{urlencode(params, doseq=True)}" if params else ""
        url = f"{self.url}{path}{query_string}"
        headers = {
            "Accept": "application/json",
            "apikey": api_key,
        }
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        if body is not None:
            headers["Content-Type"] = "application/json"
        if prefer:
            headers["Prefer"] = prefer

        request = Request(
            url,
            data=(
                json.dumps(body, default=self._serialize_json_value).encode("utf-8")
                if body is not None
                else None
            ),
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = response.read()
                decoded = json.loads(payload.decode("utf-8")) if payload else None
                if return_headers:
                    return decoded, dict(response.headers.items())
                return decoded
        except HTTPError as exc:
            error_body = exc.read().decode("utf-8", errors="replace")
            try:
                error_data = json.loads(error_body)
                if not isinstance(error_data, dict):
                    raise ValueError("Supabase error response is not a JSON object.")
                message = (
                    error_data.get("message")
                    or error_data.get("msg")
                    or error_data.get("error_description")
                    or error_data.get("error")
                    or "Supabase request failed."
                )
            except (json.JSONDecodeError, ValueError):
                message = "Supabase request failed."
            raise SupabaseAPIError(exc.code, str(message)) from exc
        except URLError as exc:
            raise SupabaseAPIError(502, "Supabase could not be reached.") from exc
        except TimeoutError as exc:
            raise SupabaseAPIError(504, "Supabase request timed out.") from exc

    @staticmethod
    def _serialize_json_value(value):
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if isinstance(value, (Decimal, UUID)):
            return str(value)
        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable.")

    def get_auth_user(self, access_token):
        return self.request("GET", "/auth/v1/user", access_token=access_token)

    def get_profile(self, access_token, user_id):
        rows = self.request(
            "GET",
            "/rest/v1/profiles",
            access_token=access_token,
            params={
                "select": "id,email,first_name,last_name,role,is_active",
                "id": f"eq.{user_id}",
                "limit": "1",
            },
        )
        return rows[0] if rows else None

    def select(self, access_token, table, params=None, *, count=False, return_headers=False):
        return self.request(
            "GET",
            f"/rest/v1/{table}",
            access_token=access_token,
            params=params,
            prefer="count=exact" if count else None,
            return_headers=return_headers,
        )

    def insert(self, access_token, table, rows):
        return self.request(
            "POST",
            f"/rest/v1/{table}",
            access_token=access_token,
            body=rows,
            prefer="return=representation",
        )

    def update(self, access_token, table, filters, values):
        params = dict(filters)
        return self.request(
            "PATCH",
            f"/rest/v1/{table}",
            access_token=access_token,
            body=values,
            params=params,
            prefer="return=representation",
        )

    def delete(self, access_token, table, filters):
        return self.request(
            "DELETE",
            f"/rest/v1/{table}",
            access_token=access_token,
            params=filters,
            prefer="return=representation",
        )

    def rpc(self, access_token, function_name, arguments):
        return self.request(
            "POST",
            f"/rest/v1/rpc/{function_name}",
            access_token=access_token,
            body=arguments,
        )

    def admin_create_user(self, email, password, metadata=None):
        return self.request(
            "POST",
            "/auth/v1/admin/users",
            body={
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": metadata or {},
            },
            admin=True,
        )

    def admin_update_user(self, user_id, values):
        return self.request(
            "PUT",
            f"/auth/v1/admin/users/{user_id}",
            body=values,
            admin=True,
        )
