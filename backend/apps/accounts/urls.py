from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts.views import (
    AuthStatusView,
    CurrentUserView,
    MechanicDirectoryViewSet,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("mechanics", MechanicDirectoryViewSet, basename="mechanic")

urlpatterns = [
    path("auth/status/", AuthStatusView.as_view(), name="auth-status"),
    path("users/me/", CurrentUserView.as_view(), name="current-user"),
    path("", include(router.urls)),
]
