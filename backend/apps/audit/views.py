from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated

from apps.common.views import SupabaseViewSet


class AuditLogSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    actor_id = serializers.UUIDField()
    action = serializers.CharField()
    target_type = serializers.CharField()
    target_id = serializers.CharField()
    details = serializers.JSONField()
    created_at = serializers.DateTimeField()


class AuditLogViewSet(SupabaseViewSet):
    table = "audit_logs"
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]
    read_only = True
    filterset_fields = ("actor_id", "action", "target_type", "target_id")
    search_fields = ("action", "target_type", "target_id")
    ordering_fields = ("created_at", "action")
    list_fields = "id,actor_id,action,target_type,target_id,details,created_at"
