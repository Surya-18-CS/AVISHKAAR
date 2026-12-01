from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import Notification, User

router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
    dependencies=[Depends(require_roles("admin", "manager", "rep"))],
)


@router.get("")
def list_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Notification)
    if current_user.role != "admin":
        q = q.filter(
            or_(
                Notification.user_id == current_user.id,
                Notification.target_role == current_user.role,
                (Notification.user_id.is_(None) & Notification.target_role.is_(None)),
            )
        )
    items = q.order_by(desc(Notification.created_at)).limit(60).all()
    unread_count = sum(1 for i in items if not i.is_read)
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "category": n.category,
                "related_lead_id": n.related_lead_id,
                "is_read": n.is_read,
                "created_at": n.created_at,
            }
            for n in items
        ],
    }


@router.patch("/{notif_id}/read")
def mark_read(
    notif_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notif = db.query(Notification).filter(Notification.id == notif_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"message": "Marked as read"}


@router.post("/read-all")
def mark_all_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Notification).filter(Notification.is_read == False)  # noqa: E712
    if current_user.role != "admin":
        q = q.filter(
            or_(
                Notification.user_id == current_user.id,
                Notification.target_role == current_user.role,
                (Notification.user_id.is_(None) & Notification.target_role.is_(None)),
            )
        )
    for n in q.all():
        n.is_read = True
    db.commit()
    return {"message": "All notifications marked as read"}
