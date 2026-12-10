from decimal import Decimal

from rest_framework import serializers


class ServiceScheduleSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    vehicle = serializers.IntegerField(source="vehicle_id", min_value=1)
    service_type = serializers.CharField(max_length=120)
    interval_km = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    interval_months = serializers.IntegerField(min_value=1, max_value=32767, required=False, allow_null=True)
    next_due_km = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    next_due_date = serializers.DateField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def validate(self, attrs):
        current = self.initial_data
        interval_km = attrs.get("interval_km", current.get("interval_km"))
        interval_months = attrs.get("interval_months", current.get("interval_months"))
        if not interval_km and not interval_months:
            raise serializers.ValidationError("Provide at least one service interval.")
        return attrs


class FuelRecordSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    vehicle = serializers.IntegerField(source="vehicle_id", min_value=1)
    recorded_by = serializers.UUIDField(read_only=True)
    recorded_on = serializers.DateField()
    odometer_km = serializers.IntegerField(min_value=0)
    quantity_litres = serializers.DecimalField(max_digits=10, decimal_places=3, min_value=Decimal("0.001"))
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=4, min_value=Decimal("0.0001"))
    currency = serializers.RegexField(r"^[A-Za-z]{3}$")
    fuel_type = serializers.CharField(max_length=40, required=False, allow_blank=True)
    created_at = serializers.DateTimeField(read_only=True)

    def validate_currency(self, value):
        return value.upper()


class ExpenseRecordSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    vehicle = serializers.IntegerField(source="vehicle_id", min_value=1)
    recorded_by = serializers.UUIDField(read_only=True)
    incurred_on = serializers.DateField()
    category = serializers.ChoiceField(choices=["toll", "parking", "repair", "insurance", "other"])
    description = serializers.CharField(max_length=200)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    currency = serializers.RegexField(r"^[A-Za-z]{3}$")
    created_at = serializers.DateTimeField(read_only=True)

    def validate_currency(self, value):
        return value.upper()


class VehicleDocumentSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    vehicle = serializers.IntegerField(source="vehicle_id", min_value=1)
    document_type = serializers.ChoiceField(choices=["registration", "insurance", "inspection", "other"])
    reference = serializers.CharField(max_length=200)
    expires_on = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    created_at = serializers.DateTimeField(read_only=True)


class DashboardVehiclesSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    active = serializers.IntegerField()


class DashboardMaintenanceSerializer(serializers.Serializer):
    open = serializers.IntegerField()
    in_progress = serializers.IntegerField()


class DashboardSummarySerializer(serializers.Serializer):
    vehicles = DashboardVehiclesSerializer()
    maintenance = DashboardMaintenanceSerializer()
    overdue_schedules = serializers.IntegerField()
    overdue_documents = serializers.IntegerField()
    expiring_documents = serializers.IntegerField()


class CostReportItemSerializer(serializers.Serializer):
    currency = serializers.CharField()
    total = serializers.CharField()


class ReportCurrencyTotalSerializer(serializers.Serializer):
    currency = serializers.CharField()
    total = serializers.DecimalField(max_digits=24, decimal_places=7)


class MaintenanceStatusCountSerializer(serializers.Serializer):
    status = serializers.CharField()
    count = serializers.IntegerField()


class MaintenanceReportSerializer(serializers.Serializer):
    total_requests = serializers.IntegerField()
    by_status = MaintenanceStatusCountSerializer(many=True)
    completed_costs = ReportCurrencyTotalSerializer(many=True)


class FleetVehiclesReportSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    active = serializers.IntegerField()
    inactive = serializers.IntegerField()
    retired = serializers.IntegerField()


class FleetAssignmentsReportSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    active = serializers.IntegerField()
    started_in_period = serializers.IntegerField()
    ended_in_period = serializers.IntegerField()


class FleetReportSerializer(serializers.Serializer):
    vehicles = FleetVehiclesReportSerializer()
    assignments = FleetAssignmentsReportSerializer()


class FuelReportSerializer(serializers.Serializer):
    currency = serializers.CharField()
    fill_count = serializers.IntegerField()
    litres = serializers.DecimalField(max_digits=20, decimal_places=3)
    total = serializers.DecimalField(max_digits=24, decimal_places=7)


class ComplianceReportSerializer(serializers.Serializer):
    overdue_schedules = serializers.IntegerField()
    due_soon_schedules = serializers.IntegerField()
    expired_documents = serializers.IntegerField()
    expiring_documents = serializers.IntegerField()


class ReportOverviewSerializer(serializers.Serializer):
    costs = ReportCurrencyTotalSerializer(many=True)
    maintenance = MaintenanceReportSerializer()
    fleet = FleetReportSerializer()
    fuel = FuelReportSerializer(many=True)
    compliance = ComplianceReportSerializer()


class CalendarEventSerializer(serializers.Serializer):
    id = serializers.CharField()
    kind = serializers.ChoiceField(choices=["maintenance", "service_due"])
    title = serializers.CharField()
    starts_at = serializers.CharField()
    all_day = serializers.BooleanField()
    status = serializers.CharField()
    priority = serializers.CharField(allow_blank=True)
    vehicle_id = serializers.IntegerField(allow_null=True)
    vehicle_label = serializers.CharField()


class CalendarEventsResponseSerializer(serializers.Serializer):
    events = CalendarEventSerializer(many=True)
