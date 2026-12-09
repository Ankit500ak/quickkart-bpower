"""Writing admin audit-log rows (gap #9).

The helper only ADDS the row — the caller's transaction commits it
together with the action itself, so an action can never land
without its log entry (or vice versa).
"""

import uuid

from sqlalchemy.orm import Session

from ..models.audit import AdminAuditLog
from ..models.users import User


def log_admin_action(
    db: Session,
    admin: User,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | str,
    detail: dict | None = None,
) -> AdminAuditLog:
    entry = AdminAuditLog(
        admin_user_id=admin.id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        detail=detail,
    )
    db.add(entry)
    db.flush()
    return entry
