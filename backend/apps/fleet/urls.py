from rest_framework.routers import DefaultRouter

from apps.fleet.views import AssignmentViewSet, DriverViewSet, VehicleViewSet

router = DefaultRouter()
router.register("vehicles", VehicleViewSet, basename="vehicle")
router.register("drivers", DriverViewSet, basename="driver")
router.register("assignments", AssignmentViewSet, basename="assignment")

urlpatterns = router.urls
