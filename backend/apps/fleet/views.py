from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.permissions import IsManagerOrReadOnly
from apps.common.supabase import SupabaseAPIError
from apps.common.views import SupabaseViewSet
from apps.fleet.serializers import (
    DriverSerializer,
    EndAssignmentSerializer,
    VehicleAssignmentSerializer,
    VehicleSerializer,
)


class VehicleViewSet(SupabaseViewSet):
    table = "vehicles"
    serializer_class = VehicleSerializer
    permission_classes = [IsManagerOrReadOnly]
    filterset_fields = ("status", "make", "model", "year")
    search_fields = ("vehicle_code", "registration_number", "make", "model", "vin")
    ordering_fields = ("registration_number", "year", "odometer_km", "created_at")
    http_method_names = ["get", "post", "patch", "head", "options"]

    def query_params(self, request):
        params, page, page_size = super().query_params(request)
        include_inactive = request.query_params.get("include_inactive", "").lower() == "true"
        if include_inactive and "status" not in request.query_params:
            params["status"] = "neq.retired"
        return params, page, page_size


class DriverViewSet(SupabaseViewSet):
    table = "drivers"
    serializer_class = DriverSerializer
    permission_classes = [IsManagerOrReadOnly]
    filterset_fields = ("is_active", "licence_expiry")
    search_fields = ("first_name", "last_name", "licence_number", "email", "phone")
    ordering_fields = ("first_name", "last_name", "licence_expiry", "created_at")
    http_method_names = ["get", "post", "patch", "head", "options"]


class AssignmentViewSet(SupabaseViewSet):
    table = "vehicle_assignments"
    serializer_class = VehicleAssignmentSerializer
    permission_classes = [IsManagerOrReadOnly]
    filterset_fields = ("vehicle_id", "driver_id", "ended_at")
    search_fields = ()
    ordering_fields = ("started_at", "ended_at", "created_at")
    http_method_names = ["get", "post", "head", "options"]

    def query_params(self, request):
        params, page, page_size = super().query_params(request)
        params["select"] = (
            "*,vehicle:vehicles(id,vehicle_code,registration_number),"
            "driver:drivers(id,first_name,last_name)"
        )
        return params, page, page_size

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        started_at = values.get("started_at") or timezone.now()
        try:
            row = self.client.rpc(
                self.access_token,
                "create_fleetcare_assignment",
                {
                    "p_vehicle_id": values["vehicle_id"],
                    "p_driver_id": values["driver_id"],
                    "p_started_at": started_at.isoformat(),
                    "p_odometer_out_km": values["odometer_out_km"],
                    "p_notes": values.get("notes", ""),
                },
            )
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)
        if isinstance(row, list):
            row = row[0] if row else None
        if not row:
            raise ValidationError({"detail": "Assignment was not created."})
        return Response(self.serializer_class(row).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[IsManagerOrReadOnly], url_path="end")
    def end(self, request, pk=None):
        serializer = EndAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        ended_at = values.get("ended_at") or timezone.now()
        try:
            row = self.client.rpc(
                self.access_token,
                "end_fleetcare_assignment",
                {
                    "p_assignment_id": int(pk),
                    "p_ended_at": ended_at.isoformat(),
                    "p_odometer_in_km": values["odometer_in_km"],
                    "p_notes": values.get("notes"),
                },
            )
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)
        if isinstance(row, list):
            row = row[0] if row else None
        if not row:
            raise ValidationError({"detail": "Assignment was not ended."})
        return Response(self.serializer_class(row).data)
