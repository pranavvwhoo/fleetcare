from django.contrib import admin

from apps.fleet.models import Driver, Vehicle, VehicleAssignment


class ReadOnlyModelAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register((Vehicle, Driver, VehicleAssignment), ReadOnlyModelAdmin)
