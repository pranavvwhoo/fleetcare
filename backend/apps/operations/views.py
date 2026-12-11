from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema

from apps.accounts.permissions import CanViewFleetReports, IsManagerOrReadOnly
from apps.common.supabase import SupabaseAPIError
from apps.common.views import SupabaseViewSet
from apps.operations.serializers import (
    CostReportItemSerializer,
    CalendarEventsResponseSerializer,
    DashboardSummarySerializer,
    ExpenseRecordSerializer,
    FuelRecordSerializer,
    ReportOverviewSerializer,
    ServiceScheduleSerializer,
)

CALENDAR_TIME_ZONE = ZoneInfo("Asia/Kolkata")


def _parse_report_date(field, value):
    if not value:
        return None
    try:
        parsed_date = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidationError({field: "Use YYYY-MM-DD."}) from exc
    if parsed_date.isoformat() != value:
        raise ValidationError({field: "Use YYYY-MM-DD."})
    return parsed_date


def _report_date_range(request):
    start = _parse_report_date("start", request.query_params.get("start"))
    end = _parse_report_date("end", request.query_params.get("end"))
    if start and end and start > end:
        raise ValidationError({"end": "End date must be on or after start date."})
    return start, end


class ServiceScheduleViewSet(SupabaseViewSet):
    table = "service_schedules"
    serializer_class = ServiceScheduleSerializer
    permission_classes = [IsManagerOrReadOnly]
    filterset_fields = ("vehicle_id", "is_active", "next_due_date")
    search_fields = ("service_type",)
    ordering_fields = ("next_due_date", "next_due_km", "created_at")
    list_fields = (
        "id,vehicle_id,vehicle:vehicles!service_schedules_vehicle_id_fkey(vehicle_code),"
        "service_type,interval_km,interval_months,next_due_km,next_due_date,"
        "is_active,notes,created_at,updated_at"
    )
    http_method_names = ["get", "post", "patch", "head", "options"]


class FuelRecordViewSet(SupabaseViewSet):
    table = "fuel_records"
    serializer_class = FuelRecordSerializer
    permission_classes = [IsManagerOrReadOnly]
    filterset_fields = ("vehicle_id", "currency", "recorded_on")
    search_fields = ("fuel_type",)
    ordering_fields = ("recorded_on", "quantity_litres", "unit_price", "odometer_km")
    list_fields = (
        "id,vehicle_id,vehicle:vehicles!fuel_records_vehicle_id_fkey(vehicle_code),"
        "recorded_by,recorded_on,odometer_km,quantity_litres,unit_price,"
        "currency,fuel_type,created_at"
    )
    http_method_names = ["get", "post", "head", "options"]

    def prepare_create(self, values):
        values["recorded_by"] = self.request.user.id
        values["currency"] = values["currency"].upper()
        return [values]


class ExpenseRecordViewSet(SupabaseViewSet):
    table = "expenses"
    serializer_class = ExpenseRecordSerializer
    permission_classes = [IsManagerOrReadOnly]
    filterset_fields = ("vehicle_id", "category", "currency", "incurred_on")
    search_fields = ("description",)
    ordering_fields = ("incurred_on", "amount", "category")
    list_fields = (
        "id,vehicle_id,vehicle:vehicles!expenses_vehicle_id_fkey(vehicle_code),"
        "recorded_by,incurred_on,category,description,amount,currency,created_at"
    )
    http_method_names = ["get", "post", "head", "options"]

    def prepare_create(self, values):
        values["recorded_by"] = self.request.user.id
        values["currency"] = values["currency"].upper()
        return [values]


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=DashboardSummarySerializer)
    def get(self, request):
        client = SupabaseViewSet().client
        try:
            summary = client.rpc(request.auth, "fleetcare_dashboard_summary", {})
        except SupabaseAPIError as exc:
            SupabaseViewSet.raise_supabase_error(exc)
        return Response(DashboardSummarySerializer(summary).data)


class CostReportView(APIView):
    permission_classes = [CanViewFleetReports]

    @extend_schema(
        parameters=[
            OpenApiParameter("vehicle", OpenApiTypes.INT, OpenApiParameter.QUERY),
            OpenApiParameter("start", OpenApiTypes.DATE, OpenApiParameter.QUERY),
            OpenApiParameter("end", OpenApiTypes.DATE, OpenApiParameter.QUERY),
        ],
        responses=CostReportItemSerializer(many=True),
    )
    def get(self, request):
        vehicle_id = request.query_params.get("vehicle")
        if vehicle_id:
            try:
                vehicle_id = int(vehicle_id)
            except ValueError as exc:
                raise ValidationError({"vehicle": "Enter a valid vehicle ID."}) from exc
            if vehicle_id <= 0:
                raise ValidationError({"vehicle": "Enter a valid vehicle ID."})
        start_date, end_date = _report_date_range(request)
        try:
            rows = SupabaseViewSet().client.rpc(
                request.auth,
                "fleetcare_cost_report",
                {
                    "p_vehicle_id": vehicle_id,
                    "p_start": start_date.isoformat() if start_date else None,
                    "p_end": end_date.isoformat() if end_date else None,
                },
            )
        except SupabaseAPIError as exc:
            SupabaseViewSet.raise_supabase_error(exc)
        return Response(CostReportItemSerializer(rows, many=True).data, status=status.HTTP_200_OK)


class ReportOverviewView(APIView):
    permission_classes = [CanViewFleetReports]

    @extend_schema(
        parameters=[
            OpenApiParameter("start", OpenApiTypes.DATE, OpenApiParameter.QUERY),
            OpenApiParameter("end", OpenApiTypes.DATE, OpenApiParameter.QUERY),
        ],
        responses=ReportOverviewSerializer,
    )
    def get(self, request):
        start, end = _report_date_range(request)
        try:
            report = SupabaseViewSet().client.rpc(
                request.auth,
                "fleetcare_report_overview",
                {
                    "p_start": start.isoformat() if start else None,
                    "p_end": end.isoformat() if end else None,
                },
            )
        except SupabaseAPIError as exc:
            SupabaseViewSet.raise_supabase_error(exc)
        return Response(ReportOverviewSerializer(report).data, status=status.HTTP_200_OK)


class MaintenanceCalendarEventsView(APIView):
    permission_classes = [IsAuthenticated]
    max_range_days = 93
    max_events = 1000

    @staticmethod
    def _read_events(client, access_token, table, params):
        try:
            rows, headers = client.select(
                access_token,
                table,
                params,
                count=True,
                return_headers=True,
            )
        except SupabaseAPIError as exc:
            SupabaseViewSet.raise_supabase_error(exc)
        rows = rows or []
        content_range = next(
            (value for key, value in headers.items() if key.lower() == "content-range"),
            "",
        )
        try:
            total = int(content_range.rsplit("/", 1)[1])
        except (ValueError, IndexError):
            total = len(rows)
        if total > len(rows):
            raise ValidationError(
                {"range": "Too many calendar events. Narrow the date range and try again."}
            )
        return rows

    @extend_schema(
        parameters=[
            OpenApiParameter("start", OpenApiTypes.DATE, OpenApiParameter.QUERY, required=True),
            OpenApiParameter("end", OpenApiTypes.DATE, OpenApiParameter.QUERY, required=True),
        ],
        responses=CalendarEventsResponseSerializer,
    )
    def get(self, request):
        start = _parse_report_date("start", request.query_params.get("start"))
        end = _parse_report_date("end", request.query_params.get("end"))
        if not start or not end:
            raise ValidationError({"range": "Provide both start and end dates."})
        if start > end:
            raise ValidationError({"end": "End date must be on or after start date."})
        if (end - start).days >= self.max_range_days:
            raise ValidationError({"range": "Calendar ranges cannot exceed 93 days."})

        start_at = datetime.combine(start, time.min, tzinfo=CALENDAR_TIME_ZONE)
        end_at = datetime.combine(end + timedelta(days=1), time.min, tzinfo=CALENDAR_TIME_ZONE)
        client = SupabaseViewSet().client
        request_rows = self._read_events(
            client,
            request.auth,
            "maintenance_requests",
            {
                "select": "id,title,status,priority,scheduled_at,vehicle:vehicles(id,vehicle_code,registration_number)",
                "and": f"(scheduled_at.gte.{start_at.isoformat()},scheduled_at.lt.{end_at.isoformat()})",
                "status": "not.in.(rejected,cancelled)",
                "order": "scheduled_at.asc",
                "limit": str(self.max_events),
            },
        )
        schedule_rows = self._read_events(
            client,
            request.auth,
            "service_schedules",
            {
                "select": "id,service_type,next_due_date,vehicle:vehicles(id,vehicle_code,registration_number)",
                "is_active": "eq.true",
                "and": f"(next_due_date.gte.{start.isoformat()},next_due_date.lte.{end.isoformat()})",
                "order": "next_due_date.asc",
                "limit": str(self.max_events),
            },
        )

        events = []
        for row in request_rows:
            vehicle = row.get("vehicle") or {}
            events.append(
                {
                    "id": f"maintenance-{row['id']}",
                    "kind": "maintenance",
                    "title": row["title"],
                    "starts_at": row["scheduled_at"],
                    "all_day": False,
                    "status": row["status"],
                    "priority": row["priority"],
                    "vehicle_id": vehicle.get("id"),
                    "vehicle_label": _vehicle_label(vehicle),
                }
            )
        for row in schedule_rows:
            vehicle = row.get("vehicle") or {}
            events.append(
                {
                    "id": f"schedule-{row['id']}",
                    "kind": "service_due",
                    "title": row["service_type"],
                    "starts_at": row["next_due_date"],
                    "all_day": True,
                    "status": "due",
                    "priority": "",
                    "vehicle_id": vehicle.get("id"),
                    "vehicle_label": _vehicle_label(vehicle),
                }
            )
        events.sort(key=lambda event: event["starts_at"])
        return Response({"events": events}, status=status.HTTP_200_OK)


def _vehicle_label(vehicle):
    tracking_code = vehicle.get("vehicle_code")
    registration = vehicle.get("registration_number")
    if tracking_code and registration:
        return f"{tracking_code} · {registration}"
    return tracking_code or registration or "Vehicle"
