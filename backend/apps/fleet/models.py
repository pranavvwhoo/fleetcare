import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, UniqueConstraint
from django.db.models.functions import Lower, Trim


def generate_vehicle_code():
    return f"FC-{uuid.uuid4().hex.upper()}"


class Vehicle(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        RETIRED = "retired", "Retired"

    vehicle_code = models.CharField(
        max_length=35, unique=True, default=generate_vehicle_code, editable=False
    )
    registration_number = models.CharField(max_length=24)
    make = models.CharField(max_length=80)
    model = models.CharField(max_length=80)
    year = models.PositiveSmallIntegerField(validators=[MinValueValidator(1886)])
    vin = models.CharField(max_length=32, blank=True)
    odometer_km = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["registration_number"]
        indexes = [models.Index(fields=["status", "registration_number"])]
        constraints = [
            UniqueConstraint(
                Lower(Trim("registration_number")), name="vehicle_registration_normalized_unique"
            ),
            models.CheckConstraint(condition=Q(odometer_km__gte=0), name="vehicle_odometer_nonnegative"),
            models.CheckConstraint(condition=Q(year__gte=1886), name="vehicle_year_valid"),
        ]

    def save(self, *args, **kwargs):
        self.registration_number = self.registration_number.strip().upper()
        self.vin = self.vin.strip().upper()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.registration_number} ({self.make} {self.model})"


class Driver(models.Model):
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    licence_number = models.CharField(max_length=40)
    licence_expiry = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["last_name", "first_name"]
        constraints = [
            UniqueConstraint(Lower(Trim("licence_number")), name="driver_licence_normalized_unique")
        ]

    def save(self, *args, **kwargs):
        self.licence_number = self.licence_number.strip().upper()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class VehicleAssignment(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="assignments")
    driver = models.ForeignKey(Driver, on_delete=models.PROTECT, related_name="assignments")
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_assignments"
    )
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    odometer_out_km = models.PositiveIntegerField()
    odometer_in_km = models.PositiveIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["vehicle", "ended_at"]), models.Index(fields=["driver", "ended_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["vehicle"], condition=Q(ended_at__isnull=True), name="one_active_assignment_per_vehicle"
            ),
            models.UniqueConstraint(
                fields=["driver"], condition=Q(ended_at__isnull=True), name="one_active_assignment_per_driver"
            ),
            models.CheckConstraint(
                condition=Q(ended_at__isnull=True) | Q(ended_at__gte=models.F("started_at")),
                name="assignment_end_after_start",
            ),
            models.CheckConstraint(
                condition=Q(odometer_in_km__isnull=True) | Q(odometer_in_km__gte=models.F("odometer_out_km")),
                name="assignment_odometer_not_decreasing",
            ),
        ]

    @property
    def is_active(self):
        return self.ended_at is None

    def __str__(self):
        return f"{self.vehicle.registration_number} / {self.driver} / {self.started_at:%Y-%m-%d}"
