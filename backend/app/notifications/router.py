"""In-app notification centre endpoints."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DBESError
from app.core.rbac import AuthContext, get_current_context
from app.database import get_db
from app.notifications.models import Notification

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("/")
def list_my_notifications(
    unread_only: bool = Query(default=False),
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    stmt = select(Notification).where(Notification.user_id == ctx.user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = db.execute(stmt.order_by(Notification.created_at.desc()).limit(100)).scalars().all()
    return [
        {
            "id": n.id,
            "category": n.category,
            "title_en": n.title_en,
            "title_hi": n.title_hi,
            "body_en": n.body_en,
            "body_hi": n.body_hi,
            "related_entity_type": n.related_entity_type,
            "related_entity_id": n.related_entity_id,
            "is_read": n.is_read,
            "read_at": n.read_at,
            "created_at": n.created_at,
        }
        for n in rows
    ]


@router.post("/{notification_id}/read")
def mark_notification_read(
    notification_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    notif = db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == ctx.user.id,
        )
    ).scalar_one_or_none()
    if not notif:
        raise DBESError(status_code=404, code="notification_not_found", message_en="Notification not found.")
    notif.is_read = True
    notif.read_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": notif.id, "is_read": True}
