from django.contrib import admin

from apps.operations.models import ExpenseRecord, FuelRecord, ServiceSchedule, VehicleDocument


class ReadOnlyModelAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register((ServiceSchedule, FuelRecord, ExpenseRecord, VehicleDocument), ReadOnlyModelAdmin)
