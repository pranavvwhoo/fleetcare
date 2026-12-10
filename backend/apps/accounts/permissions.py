from rest_framework.permissions import BasePermission, SAFE_METHODS


MANAGER_ROLES = {"admin", "fleet_manager"}
FLEET_REPORT_ROLES = MANAGER_ROLES | {"viewer"}


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == "admin")


class IsManagerOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.method in SAFE_METHODS or request.user.role in MANAGER_ROLES


class IsManager(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in MANAGER_ROLES
        )


class CanViewFleetReports(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in FLEET_REPORT_ROLES
        )
