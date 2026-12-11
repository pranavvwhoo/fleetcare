from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import IsManager
from apps.common.supabase import SupabaseAPIError
from apps.common.views import SupabaseViewSet
from apps.maintenance.serializers import (
    AssignmentMechanicSerializer,
    ClosureReasonSerializer,
    CompletionSerializer,
    MaintenanceRecordSerializer,
    MaintenanceRequestSerializer,
    MaintenanceStatusHistorySerializer,
    ScheduleMaintenanceSerializer,
)


class MaintenanceRequestViewSet(SupabaseViewSet):
    table = "maintenance_requests"
    serializer_class = MaintenanceRequestSerializer
    filterset_fields = ("status", "priority", "vehicle_id", "assigned_mechanic_id")
    search_fields = ("title", "description")
    ordering_fields = ("created_at", "updated_at", "scheduled_at", "priority", "status")
    list_fields = (
        "id,vehicle_id,vehicle:vehicles!maintenance_requests_vehicle_id_fkey("
        "vehicle_code,registration_number),requester_id,assigned_mechanic_id,"
        "assigned_mechanic:profiles!maintenance_requests_assigned_mechanic_id_fkey("
        "first_name,last_name),title,description,priority,status,closure_reason,"
        "scheduled_at,created_at,updated_at"
    )
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if self.action in {"create", "approve", "assign", "reject", "cancel", "schedule"}:
            return [IsManager()]
        return [IsAuthenticated()]

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        values["requester_id"] = request.user.id
        values["status"] = "submitted"
        try:
            rows = self.client.insert(self.access_token, self.table, [values])
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)
        return Response(self.serializer_class(rows[0]).data, status=status.HTTP_201_CREATED)

    def _set_status(self, request, status_value, reason=""):
        values = {"status": status_value}
        if status_value in {"rejected", "cancelled"}:
            values["closure_reason"] = reason
        try:
            rows = self.client.update(
                self.access_token,
                self.table,
                {"id": f"eq.{request}"}, values,
            )
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)
        if not rows:
            from rest_framework.exceptions import NotFound

            raise NotFound("Maintenance request not found or not accessible.")
        return rows[0]

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        row = self._set_status(pk, "approved")
        return Response(self.serializer_class(row).data)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        serializer = AssignmentMechanicSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            row = self.client.rpc(
                self.access_token,
                "assign_fleetcare_mechanic",
                {"p_request_id": int(pk), "p_mechanic_id": str(serializer.validated_data["assigned_mechanic"])},
            )
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)
        if isinstance(row, list):
            row = row[0] if row else None
        if not row:
            raise ValidationError({"detail": "Mechanic could not be assigned."})
        return Response(self.serializer_class(row).data)

    @action(detail=True, methods=["post"])
    def schedule(self, request, pk=None):
        serializer = ScheduleMaintenanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        scheduled_at = serializer.validated_data["scheduled_at"]
        if scheduled_at <= timezone.now():
            raise ValidationError({"scheduled_at": "Choose a future appointment time."})
        try:
            row = self.client.rpc(
                self.access_token,
                "schedule_fleetcare_maintenance",
                {"p_request_id": int(pk), "p_scheduled_at": scheduled_at},
            )
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)
        if isinstance(row, list):
            row = row[0] if row else None
        if not row:
            raise ValidationError({"detail": "Maintenance appointment could not be scheduled."})
        return Response(self.serializer_class(row).data)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        if request.user.role not in {"admin", "fleet_manager", "mechanic"}:
            raise PermissionDenied("Only a manager or the assigned Mechanic can start work.")
        row = self._set_status(pk, "in_progress")
        return Response(self.serializer_class(row).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        serializer = ClosureReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = self._set_status(pk, "rejected", serializer.validated_data["reason"])
        return Response(self.serializer_class(row).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        serializer = ClosureReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = self._set_status(pk, "cancelled", serializer.validated_data["reason"])
        return Response(self.serializer_class(row).data)

    @action(detail=True, methods=["get"], permission_classes=[IsAuthenticated])
    def history(self, request, pk=None):
        try:
            rows = self.client.select(
                self.access_token,
                "maintenance_status_history",
                {"select": "*", "request_id": f"eq.{pk}", "order": "created_at.asc"},
            )
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)
        return Response(MaintenanceStatusHistorySerializer(rows, many=True).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        if request.user.role not in {"admin", "fleet_manager", "mechanic"}:
            raise PermissionDenied("Only a manager or the assigned Mechanic can complete work.")
        serializer = CompletionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        if values["completed_on"] > timezone.localdate():
            raise ValidationError({"completed_on": "Completion date cannot be in the future."})
        try:
            row = self.client.rpc(
                self.access_token,
                "complete_fleetcare_maintenance",
                {
                    "p_request_id": int(pk),
                    "p_service_details": values["service_details"],
                    "p_completed_on": values["completed_on"].isoformat(),
                    "p_odometer_km": values["odometer_km"],
                    "p_cost_amount": str(values["cost_amount"]),
                    "p_currency": values["currency"],
                },
            )
        except SupabaseAPIError as exc:
            self.raise_supabase_error(exc)
        if isinstance(row, list):
            row = row[0] if row else None
        if not row:
            raise ValidationError({"detail": "Maintenance could not be completed."})
        return Response(MaintenanceRecordSerializer(row).data, status=status.HTTP_201_CREATED)


class MaintenanceRecordViewSet(SupabaseViewSet):
    table = "maintenance_records"
    serializer_class = MaintenanceRecordSerializer
    permission_classes = [IsAuthenticated]
    read_only = True
    filterset_fields = ("request_id", "currency", "completed_on")
    search_fields = ("service_details",)
    ordering_fields = ("completed_on", "cost_amount", "created_at")
    list_fields = "id,request_id,service_details,completed_on,odometer_km,cost_amount,currency,created_at"
