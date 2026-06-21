from .models import AuditLog


def log_audit(action, user, model_name, record_id):
    AuditLog.objects.create(
        action=action,
        user=user,
        model_name=model_name,
        record_id=record_id,
    )
