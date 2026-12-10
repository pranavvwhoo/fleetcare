from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import record_audit
from apps.fleet.models import Vehicle
from apps.maintenance.models import MaintenanceRecord, MaintenanceRequest, MaintenanceStatusHistory

TRANSITIONS = {
    MaintenanceRequest.Status.SUBMITTED: {
        MaintenanceRequest.Status.APPROVED,
        MaintenanceRequest.Status.REJECTED,
        MaintenanceRequest.Status.CANCELLED,
    },
    MaintenanceRequest.Status.APPROVED: {
        MaintenanceRequest.Status.ASSIGNED,
        MaintenanceRequest.Status.REJECTED,
        MaintenanceRequest.Status.CANCELLED,
    },
    MaintenanceRequest.Status.ASSIGNED: {
        MaintenanceRequest.Status.IN_PROGRESS,
        MaintenanceRequest.Status.REJECTED,
        MaintenanceRequest.Status.CANCELLED,
    },
    MaintenanceRequest.Status.IN_PROGRESS: {MaintenanceRequest.Status.COMPLETED},
    MaintenanceRequest.Status.COMPLETED: set(),
    MaintenanceRequest.Status.REJECTED: set(),
    MaintenanceRequest.Status.CANCELLED: set(),
}


@transaction.atomic
def create_request(*, actor, vehicle, **fields):
    request = MaintenanceRequest.objects.create(vehicle=vehicle, requester=actor, **fields)
    MaintenanceStatusHistory.objects.create(
        request=request, from_status="", to_status=request.status, actor=actor
    )
    record_audit(actor, "maintenance.created", request, {"vehicle": vehicle.registration_number})
    return request


@transaction.atomic
def change_status(*, actor, request_id, to_status, reason=""):
    request = MaintenanceRequest.objects.select_for_update().get(pk=request_id)
    if to_status not in TRANSITIONS[request.status]:
        raise ValidationError({"status": f"Cannot change status from {request.status} to {to_status}."})
    if to_status in {MaintenanceRequest.Status.REJECTED, MaintenanceRequest.Status.CANCELLED} and not reason.strip():
        raise ValidationError({"reason": "A reason is required to reject or cancel a request."})
    if to_status == MaintenanceRequest.Status.CANCELLED and request.status == MaintenanceRequest.Status.IN_PROGRESS:
        raise ValidationError({"status": "Work in progress cannot be cancelled."})
    old_status = request.status
    request.status = to_status
    if to_status in {MaintenanceRequest.Status.REJECTED, MaintenanceRequest.Status.CANCELLED}:
        request.closure_reason = reason.strip()
    request.save(update_fields=["status", "closure_reason", "updated_at"])
    MaintenanceStatusHistory.objects.create(
        request=request, from_status=old_status, to_status=to_status, reason=reason.strip(), actor=actor
    )
    record_audit(actor, f"maintenance.{to_status}", request, {"from": old_status, "reason": reason.strip()})
    return request


@transaction.atomic
def assign_mechanic(*, actor, request_id, mechanic):
    request = MaintenanceRequest.objects.select_for_update().get(pk=request_id)
    if request.status != MaintenanceRequest.Status.APPROVED:
        raise ValidationError({"status": "Only approved requests can be assigned."})
    if mechanic.role != "mechanic" or not mechanic.is_active:
        raise ValidationError({"assigned_mechanic": "Select an active user with the Mechanic role."})
    request.assigned_mechanic = mechanic
    request.status = MaintenanceRequest.Status.ASSIGNED
    request.save(update_fields=["assigned_mechanic", "status", "updated_at"])
    MaintenanceStatusHistory.objects.create(
        request=request,
        from_status=MaintenanceRequest.Status.APPROVED,
        to_status=MaintenanceRequest.Status.ASSIGNED,
        reason=f"Assigned to {mechanic.email}",
        actor=actor,
    )
    record_audit(actor, "maintenance.assigned", request, {"mechanic": mechanic.email})
    return request


@transaction.atomic
def complete_request(*, actor, request_id, service_details, completed_on, odometer_km, cost_amount, currency):
    request = MaintenanceRequest.objects.select_for_update().select_related("vehicle").get(pk=request_id)
    if MaintenanceRequest.Status.COMPLETED not in TRANSITIONS[request.status]:
        raise ValidationError({"status": "Only in-progress work can be completed."})
    if completed_on > timezone.localdate():
        raise ValidationError({"completed_on": "Completion date cannot be in the future."})
    vehicle = Vehicle.objects.select_for_update().get(pk=request.vehicle_id)
    if odometer_km < vehicle.odometer_km:
        raise ValidationError({"odometer_km": "Odometer readings cannot decrease."})
    record = MaintenanceRecord.objects.create(
        request=request,
        service_details=service_details,
        completed_on=completed_on,
        odometer_km=odometer_km,
        cost_amount=cost_amount,
        currency=currency.upper(),
    )
    vehicle.odometer_km = odometer_km
    vehicle.save(update_fields=["odometer_km", "updated_at"])
    old_status = request.status
    request.status = MaintenanceRequest.Status.COMPLETED
    request.save(update_fields=["status", "updated_at"])
    MaintenanceStatusHistory.objects.create(
        request=request,
        from_status=old_status,
        to_status=request.status,
        actor=actor,
    )
    record_audit(actor, "maintenance.completed", request, {"record_id": record.pk, "cost": str(cost_amount)})
    return record
