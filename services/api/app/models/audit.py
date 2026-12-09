"""Admin audit log (real-world gap #9).

Every consequential admin action — vendor approve/reject,
commission settlement, product edit/delete, category create/update/
delete, order cancellation — writes one row here BEFORE the action
commits, so the log and the action land in the same transaction and
neither can exist without the other. `detail` carries the
action-specific facts (old/new status, amounts, whether a settled
commission reversal was a clawback, …) as JSON.
"""

import uuid

from sqlalchemy import ForeignKey, JSON, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.base import Base
from .common import TimestampMixin, new_uuid


class AdminAuditLog(TimestampMixin, Base):
    __tablename__ = "admin_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    admin_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    # e.g. 'vendor.approve', 'commission.settle', 'product.delete',
    # 'category.create', 'order.cancel'
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[dict | None] = mapped_column(JSON)

    admin: Mapped["User"] = relationship()
