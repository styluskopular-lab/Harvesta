from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.notification import NotificationLog
from app.models.user import User
from app.schemas.notification import NotificationRead

router = APIRouter(prefix="/notifications", tags=["Notifications"])

_IN_APP_EVENTS = (
    "order_created",
    "incoming_order",
    "order_payment_confirmed",
    "delivery_status",
)


@router.get("/", response_model=List[NotificationRead])
def list_notifications(
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(NotificationLog)
        .filter(
            NotificationLog.user_id == current_user.id,
            NotificationLog.event_type.in_(_IN_APP_EVENTS),
        )
        .order_by(NotificationLog.created_at.desc(), NotificationLog.id.desc())
        .limit(limit * 2)
        .all()
    )
    notifications = []
    seen_events = set()
    for row in rows:
        event_key = (row.event_type, row.subject, row.message)
        if event_key not in seen_events:
            notifications.append(row)
            seen_events.add(event_key)
        if len(notifications) == limit:
            break
    return notifications
