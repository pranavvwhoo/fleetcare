from rest_framework.routers import DefaultRouter

from apps.maintenance.views import MaintenanceRecordViewSet, MaintenanceRequestViewSet

router = DefaultRouter()
router.register("maintenance-requests", MaintenanceRequestViewSet, basename="maintenance-request")
router.register("maintenance-records", MaintenanceRecordViewSet, basename="maintenance-record")

urlpatterns = router.urls
