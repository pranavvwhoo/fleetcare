from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.operations.views import (
    CostReportView,
    DashboardView,
    ExpenseRecordViewSet,
    FuelRecordViewSet,
    MaintenanceCalendarEventsView,
    ReportOverviewView,
    ServiceScheduleViewSet,
    VehicleDocumentViewSet,
)

router = DefaultRouter()
router.register("service-schedules", ServiceScheduleViewSet, basename="service-schedule")
router.register("fuel-records", FuelRecordViewSet, basename="fuel-record")
router.register("expenses", ExpenseRecordViewSet, basename="expense")
router.register("vehicle-documents", VehicleDocumentViewSet, basename="vehicle-document")

urlpatterns = [
    path("dashboard/summary/", DashboardView.as_view(), name="dashboard-summary"),
    path("reports/costs/", CostReportView.as_view(), name="cost-report"),
    path("reports/overview/", ReportOverviewView.as_view(), name="report-overview"),
    path("maintenance-calendar/events/", MaintenanceCalendarEventsView.as_view(), name="maintenance-calendar-events"),
] + router.urls
