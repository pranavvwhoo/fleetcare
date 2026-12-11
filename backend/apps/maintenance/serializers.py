from rest_framework import serializers


class MaintenanceRequestSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    vehicle = serializers.IntegerField(source="vehicle_id", min_value=1)
    vehicle_code = serializers.SerializerMethodField()
    vehicle_registration = serializers.SerializerMethodField()
    requester_id = serializers.UUIDField(read_only=True)
    assigned_mechanic_id = serializers.UUIDField(read_only=True, allow_null=True)
    mechanic_name = serializers.SerializerMethodField()
    title = serializers.CharField(max_length=160)
    description = serializers.CharField()
    priority = serializers.ChoiceField(
        choices=["low", "normal", "high", "urgent"], required=False
    )
    status = serializers.CharField(read_only=True)
    closure_reason = serializers.CharField(read_only=True)
    scheduled_at = serializers.DateTimeField(read_only=True, allow_null=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    @staticmethod
    def get_vehicle_code(obj):
        vehicle = obj.get("vehicle")
        return vehicle.get("vehicle_code") if isinstance(vehicle, dict) else None

    @staticmethod
    def get_vehicle_registration(obj):
        vehicle = obj.get("vehicle")
        return vehicle.get("registration_number") if isinstance(vehicle, dict) else None

    @staticmethod
    def get_mechanic_name(obj):
        mechanic = obj.get("assigned_mechanic")
        if not isinstance(mechanic, dict):
            return None
        name = " ".join(
            part for part in (mechanic.get("first_name", ""), mechanic.get("last_name", "")) if part
        )
        return name or None


class ScheduleMaintenanceSerializer(serializers.Serializer):
    scheduled_at = serializers.DateTimeField()

    def validate(self, attrs):
        raw_value = self.initial_data.get("scheduled_at")
        if isinstance(raw_value, str) and not (
            raw_value.endswith("Z")
            or any(raw_value.endswith(offset) for offset in ("+00:00", "-00:00"))
            or (
                len(raw_value) >= 6
                and raw_value[-6] in "+-"
                and raw_value[-3] == ":"
                and raw_value[-5:-3].isdigit()
                and raw_value[-2:].isdigit()
            )
        ):
            raise serializers.ValidationError(
                {"scheduled_at": "Include a timezone offset, for example +05:30."}
            )
        return attrs


class AssignmentMechanicSerializer(serializers.Serializer):
    assigned_mechanic = serializers.UUIDField()


class ClosureReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(trim_whitespace=True, allow_blank=False)


class CompletionSerializer(serializers.Serializer):
    service_details = serializers.CharField(trim_whitespace=True, allow_blank=False)
    completed_on = serializers.DateField()
    odometer_km = serializers.IntegerField(min_value=0)
    cost_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    currency = serializers.RegexField(r"^[A-Za-z]{3}$")

    def validate_currency(self, value):
        return value.upper()


class MaintenanceRecordSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    request_id = serializers.IntegerField()
    service_details = serializers.CharField()
    completed_on = serializers.DateField()
    odometer_km = serializers.IntegerField(min_value=0)
    cost_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    currency = serializers.RegexField(r"^[A-Z]{3}$")
    created_at = serializers.DateTimeField(read_only=True)


class MaintenanceStatusHistorySerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    request_id = serializers.IntegerField()
    from_status = serializers.CharField(allow_blank=True)
    to_status = serializers.CharField()
    reason = serializers.CharField(allow_blank=True)
    actor_id = serializers.UUIDField()
    created_at = serializers.DateTimeField()
