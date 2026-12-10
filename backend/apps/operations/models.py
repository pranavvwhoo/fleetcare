from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q

from apps.fleet.models import Vehicle

currency_validator = RegexValidator(r"^[A-Z]{3}$", "Use a 3-letter uppercase currency code.")


class ServiceSchedule(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="service_schedules")
    service_type = models.CharField(max_length=120)
    interval_km = models.PositiveIntegerField(null=True, blank=True)
    interval_months = models.PositiveSmallIntegerField(null=True, blank=True)
    next_due_km = models.PositiveIntegerField(null=True, blank=True)
    next_due_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    ~Q(interval_km__isnull=True, interval_months__isnull=True)
                    & (Q(interval_km__isnull=True) | Q(interval_km__gt=0))
                    & (Q(interval_months__isnull=True) | Q(interval_months__gt=0))
                ),
                name="schedule_has_interval",
            )
        ]
        indexes = [models.Index(fields=["is_active", "next_due_date", "next_due_km"])]


class FuelRecord(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="fuel_records")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_on = models.DateField()
    odometer_km = models.PositiveIntegerField()
    quantity_litres = models.DecimalField(
        max_digits=10, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))]
    )
    unit_price = models.DecimalField(
        max_digits=12, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))]
    )
    currency = models.CharField(max_length=3, validators=[currency_validator])
    fuel_type = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_on", "-id"]
        indexes = [models.Index(fields=["vehicle", "recorded_on"])]
        constraints = [
            models.CheckConstraint(condition=Q(odometer_km__gte=0), name="fuel_odometer_nonnegative"),
            models.CheckConstraint(condition=Q(quantity_litres__gt=0), name="fuel_quantity_positive"),
            models.CheckConstraint(condition=Q(unit_price__gt=0), name="fuel_unit_price_positive"),
        ]

    def save(self, *args, **kwargs):
        self.currency = self.currency.upper()
        return super().save(*args, **kwargs)


class ExpenseRecord(models.Model):
    class Category(models.TextChoices):
        TOLL = "toll", "Toll"
        PARKING = "parking", "Parking"
        REPAIR = "repair", "Repair"
        INSURANCE = "insurance", "Insurance"
        OTHER = "other", "Other"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="expenses")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    incurred_on = models.DateField()
    category = models.CharField(max_length=12, choices=Category.choices)
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    currency = models.CharField(max_length=3, validators=[currency_validator])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-incurred_on", "-id"]
        indexes = [models.Index(fields=["vehicle", "incurred_on", "category"])]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="expense_amount_positive")]

    def save(self, *args, **kwargs):
        self.currency = self.currency.upper()
        return super().save(*args, **kwargs)


class VehicleDocument(models.Model):
    class DocumentType(models.TextChoices):
        REGISTRATION = "registration", "Registration"
        INSURANCE = "insurance", "Insurance"
        INSPECTION = "inspection", "Inspection"
        OTHER = "other", "Other"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="documents")
    document_type = models.CharField(max_length=16, choices=DocumentType.choices)
    reference = models.CharField(max_length=200)
    expires_on = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
