from django.contrib import admin

from apps.maintenance.models import MaintenanceRecord, MaintenanceRequest, MaintenanceStatusHistory


class ReadOnlyModelAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register((MaintenanceRequest, MaintenanceRecord, MaintenanceStatusHistory), ReadOnlyModelAdmin)
