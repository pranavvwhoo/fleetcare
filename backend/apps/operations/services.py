from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.audit.services import record_audit
from apps.fleet.models import Vehicle
from apps.operations.models import ExpenseRecord, FuelRecord


@transaction.atomic
def create_fuel_record(*, actor, vehicle_id, **fields):
    vehicle = Vehicle.objects.select_for_update().get(pk=vehicle_id)
    if fields["odometer_km"] < vehicle.odometer_km:
        raise ValidationError({"odometer_km": "Odometer readings cannot decrease."})
    record = FuelRecord.objects.create(vehicle=vehicle, recorded_by=actor, **fields)
    vehicle.odometer_km = fields["odometer_km"]
    vehicle.save(update_fields=["odometer_km", "updated_at"])
    record_audit(actor, "fuel.created", record, {"amount_litres": str(record.quantity_litres)})
    return record


@transaction.atomic
def create_expense_record(*, actor, **fields):
    record = ExpenseRecord.objects.create(recorded_by=actor, **fields)
    record_audit(actor, "expense.created", record, {"amount": str(record.amount), "currency": record.currency})
    return record
