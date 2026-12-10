from rest_framework import serializers


class VehicleSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    vehicle_code = serializers.CharField(read_only=True)
    registration_number = serializers.CharField(max_length=24)
    make = serializers.CharField(max_length=80)
    model = serializers.CharField(max_length=80)
    year = serializers.IntegerField(min_value=1886, max_value=32767)
    vin = serializers.CharField(max_length=32, required=False, allow_blank=True)
    odometer_km = serializers.IntegerField(min_value=0, required=False)
    status = serializers.ChoiceField(choices=["active", "inactive", "retired"], required=False)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def validate_registration_number(self, value):
        return value.strip().upper()

    def validate_vin(self, value):
        return value.strip().upper()


class DriverSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)
    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    licence_number = serializers.CharField(max_length=40)
    licence_expiry = serializers.DateField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    def validate_licence_number(self, value):
        return value.strip().upper()


class VehicleAssignmentSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    vehicle = serializers.IntegerField(source="vehicle_id", min_value=1)
    vehicle_code = serializers.CharField(source="vehicle.vehicle_code", read_only=True)
    vehicle_registration = serializers.CharField(source="vehicle.registration_number", read_only=True)
    driver = serializers.IntegerField(source="driver_id", min_value=1)
    driver_name = serializers.SerializerMethodField()
    assigned_by = serializers.UUIDField(read_only=True)
    started_at = serializers.DateTimeField(required=False)
    ended_at = serializers.DateTimeField(read_only=True, allow_null=True)
    odometer_out_km = serializers.IntegerField(min_value=0)
    odometer_in_km = serializers.IntegerField(read_only=True, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    created_at = serializers.DateTimeField(read_only=True)

    def get_driver_name(self, obj):
        driver = obj.get("driver", {})
        if not isinstance(driver, dict):
            return None
        name = " ".join(
            part for part in (driver.get("first_name", ""), driver.get("last_name", "")) if part
        )
        return name or None


class EndAssignmentSerializer(serializers.Serializer):
    ended_at = serializers.DateTimeField(required=False)
    odometer_in_km = serializers.IntegerField(min_value=0)
    notes = serializers.CharField(required=False, allow_blank=True)
