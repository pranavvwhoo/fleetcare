from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import record_audit
from apps.fleet.models import Driver, Vehicle, VehicleAssignment


@transaction.atomic
def create_assignment(*, actor, vehicle_id, driver_id, started_at, odometer_out_km, notes=""):
    vehicle = Vehicle.objects.select_for_update().get(pk=vehicle_id)
    driver = Driver.objects.select_for_update().get(pk=driver_id)
    today = timezone.localdate()
    if vehicle.status != Vehicle.Status.ACTIVE:
        raise ValidationError({"vehicle": "Inactive or retired vehicles cannot be assigned."})
    if not driver.is_active:
        raise ValidationError({"driver": "Inactive drivers cannot be assigned."})
    if not driver.licence_expiry or driver.licence_expiry < today:
        raise ValidationError({"driver": "A valid, unexpired licence is required for assignment."})
    if VehicleAssignment.objects.filter(vehicle=vehicle, ended_at__isnull=True).exists():
        raise ValidationError({"vehicle": "This vehicle already has an active assignment."})
    if VehicleAssignment.objects.filter(driver=driver, ended_at__isnull=True).exists():
        raise ValidationError({"driver": "This driver already has an active assignment."})
    if odometer_out_km < vehicle.odometer_km:
        raise ValidationError({"odometer_out_km": "Odometer readings cannot decrease."})
    if started_at > timezone.now():
        raise ValidationError({"started_at": "An assignment cannot start in the future."})

    try:
        assignment = VehicleAssignment.objects.create(
            vehicle=vehicle,
            driver=driver,
            assigned_by=actor,
            started_at=started_at,
            odometer_out_km=odometer_out_km,
            notes=notes,
        )
    except IntegrityError as exc:
        raise ValidationError("The vehicle or driver has an active assignment.") from exc
    if odometer_out_km > vehicle.odometer_km:
        vehicle.odometer_km = odometer_out_km
        vehicle.save(update_fields=["odometer_km", "updated_at"])
    record_audit(actor, "assignment.created", assignment, {"vehicle": vehicle.registration_number, "driver": str(driver)})
    return assignment


@transaction.atomic
def end_assignment(*, actor, assignment_id, ended_at, odometer_in_km, notes=None):
    assignment = VehicleAssignment.objects.select_for_update().select_related("vehicle").get(pk=assignment_id)
    if not assignment.is_active:
        raise ValidationError({"assignment": "This assignment has already ended."})
    if ended_at < assignment.started_at:
        raise ValidationError({"ended_at": "Assignment end cannot be before its start."})
    if ended_at > timezone.now():
        raise ValidationError({"ended_at": "Assignment end cannot be in the future."})
    if odometer_in_km < max(assignment.odometer_out_km, assignment.vehicle.odometer_km):
        raise ValidationError({"odometer_in_km": "Odometer readings cannot decrease."})

    assignment.ended_at = ended_at
    assignment.odometer_in_km = odometer_in_km
    if notes is not None:
        assignment.notes = notes
    assignment.save(update_fields=["ended_at", "odometer_in_km", "notes"])
    assignment.vehicle.odometer_km = odometer_in_km
    assignment.vehicle.save(update_fields=["odometer_km", "updated_at"])
    record_audit(actor, "assignment.ended", assignment, {"odometer_in_km": odometer_in_km})
    return assignment
