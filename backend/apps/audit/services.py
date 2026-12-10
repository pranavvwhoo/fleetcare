from apps.audit.models import AuditLog


def record_audit(actor, action, target, details=None):
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target._meta.label,
        target_id=str(target.pk),
        details=details or {},
    )
