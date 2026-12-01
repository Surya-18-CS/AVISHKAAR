from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from ..models import AuditLog, LeadActivity, Notification, User


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    details: str,
    entity_id: Optional[Any] = None,
    user: Optional[User] = None,
):
    entry = AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else "system@pharmalead.ai",
        user_role=user.role if user else "system",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details,
    )
    db.add(entry)


def log_lead_activity(
    db: Session,
    lead_id: int,
    activity_type: str,
    description: str,
    user: Optional[User] = None,
    metadata: Optional[Dict[str, Any]] = None,
):
    activity = LeadActivity(
        lead_id=lead_id,
        user_id=user.id if user else None,
        actor_name=user.name if user else "PharmaLead AI Engine",
        activity_type=activity_type,
        description=description,
        metadata_json=metadata or {},
    )
    db.add(activity)


def create_notification(
    db: Session,
    title: str,
    message: str,
    category: str = "System",
    user_id: Optional[int] = None,
    target_role: Optional[str] = None,
    related_lead_id: Optional[int] = None,
):
    notif = Notification(
        user_id=user_id,
        target_role=target_role,
        title=title,
        message=message,
        category=category,
        related_lead_id=related_lead_id,
    )
    db.add(notif)
