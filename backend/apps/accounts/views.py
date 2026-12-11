from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin, IsManager
from apps.accounts.serializers import MechanicDirectorySerializer, SelfSerializer, UserSerializer
from apps.common.supabase import SupabaseAPIError, SupabaseClient
from apps.common.views import SupabaseViewSet


class UserViewSet(SupabaseViewSet):
    serializer_class = UserSerializer
    table = "profiles"
    filterset_fields = ("role", "is_active")
    search_fields = ("email", "first_name", "last_name")
    ordering_fields = ("email", "role", "created_at")
    list_fields = "id,email,first_name,last_name,role,is_active,created_at"
    permission_classes = [IsAdmin]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def create(self, request):
        serializer = self.serializer_class(data=request.data, context={"creating": True})
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data.copy()
        password = values.pop("password")
        role = values.pop("role", "viewer")
        is_active = values.pop("is_active", True)
        metadata = {key: values[key] for key in ("first_name", "last_name") if key in values}
        try:
            auth_user = self.client.admin_create_user(values["email"], password, metadata)
            user_id = auth_user["id"]
            profile_rows = self.client.request(
                "PATCH",
                "/rest/v1/profiles",
                access_token=self.access_token,
                body={
                    "first_name": metadata.get("first_name", ""),
                    "last_name": metadata.get("last_name", ""),
                    "role": role,
                    "is_active": is_active,
                },
                params={"id": f"eq.{user_id}"},
                prefer="return=representation",
            )
            if not profile_rows:
                raise NotFound("The user was created but the profile trigger did not create its profile.")
            self.client.rpc(
                self.access_token,
                "record_fleetcare_audit",
                {
                    "p_action": "user.created",
                    "p_target_type": "profiles",
                    "p_target_id": user_id,
                    "p_details": {"email": values["email"], "role": role},
                },
            )
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)
        return Response(UserSerializer(profile_rows[0]).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        serializer = self.serializer_class(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data.copy()
        password = values.pop("password", None)
        if values.get("is_active") is False and str(pk) == str(request.user.id):
            raise ValidationError({"is_active": "You cannot deactivate your own account."})
        if password:
            try:
                self.client.admin_update_user(pk, {"password": password})
            except SupabaseAPIError as exc:
                self.raise_supabase_error(exc)
        allowed_profile_fields = {"email", "first_name", "last_name", "role", "is_active"}
        profile_changes = {key: value for key, value in values.items() if key in allowed_profile_fields}
        if not profile_changes and not password:
            raise ValidationError({"detail": "Provide at least one field to update."})
        rows = []
        if profile_changes:
            try:
                if "email" in profile_changes:
                    self.client.admin_update_user(
                        pk,
                        {"email": profile_changes["email"], "email_confirm": True},
                    )
                rows = self.client.request(
                    "PATCH",
                    "/rest/v1/profiles",
                    access_token=self.access_token,
                    body=profile_changes,
                    params={"id": f"eq.{pk}"},
                    prefer="return=representation",
                )
                self.client.rpc(
                    self.access_token,
                    "record_fleetcare_audit",
                    {
                        "p_action": "user.updated",
                        "p_target_type": "profiles",
                        "p_target_id": str(pk),
                        "p_details": {"changed_fields": sorted(profile_changes)},
                    },
                )
            except SupabaseAPIError as exc:
                self.raise_supabase_error(exc)
            if not rows:
                raise NotFound("User not found.")
        return Response(UserSerializer(rows[0]).data if rows else {"id": pk})


class MechanicDirectoryViewSet(SupabaseViewSet):
    serializer_class = MechanicDirectorySerializer
    table = "profiles"
    search_fields = ("email", "first_name", "last_name")
    ordering_fields = ("email", "first_name", "last_name")
    list_fields = "id,email,first_name,last_name"
    permission_classes = [IsManager]
    read_only = True
    http_method_names = ["get", "head", "options"]

    def query_params(self, request):
        params, page, page_size = super().query_params(request)
        params["role"] = "eq.mechanic"
        params["is_active"] = "eq.true"
        return params, page, page_size


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(SelfSerializer(
            {
                "id": request.user.id,
                "email": request.user.email,
                "first_name": request.user.first_name,
                "last_name": request.user.last_name,
                "role": request.user.role,
                "is_active": request.user.is_active,
            }
        ).data)


class AuthStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"authenticated": True, "provider": "supabase"})
