"""Activity-log reads (FR-LOG-2). Writes happen in-transaction across the
services (activity.record); this is the manager/admin viewing surface,
filterable and cursor-paginated over the immutable append-only log."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ActivityLog, User
from app.schemas.activity import ActivityListResponse, ActivityLogResponse


def list_activity(
    db: Session,
    brand_id: uuid.UUID,
    *,
    actor_id: uuid.UUID | None,
    action: str | None,
    cursor: int | None,
    limit: int,
) -> ActivityListResponse:
    conditions = [ActivityLog.brand_id == brand_id]
    if actor_id is not None:
        conditions.append(ActivityLog.actor_id == actor_id)
    if action:
        conditions.append(ActivityLog.action == action)
    if cursor is not None:
        # Keyset pagination: ids are monotonic, newest first.
        conditions.append(ActivityLog.id < cursor)

    # Fetch one extra row to determine whether another page exists.
    rows = db.scalars(
        select(ActivityLog)
        .where(*conditions)
        .order_by(ActivityLog.id.desc())
        .limit(limit + 1)
    ).all()

    has_more = len(rows) > limit
    page = list(rows[:limit])

    actor_ids = {row.actor_id for row in page if row.actor_id is not None}
    names = {
        user.id: user.name
        for user in db.scalars(select(User).where(User.id.in_(actor_ids)))
    } if actor_ids else {}

    items = [
        ActivityLogResponse(
            id=row.id,
            actor_id=row.actor_id,
            actor_name=names.get(row.actor_id, "System"),
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            metadata=row.log_metadata,
            created_at=row.created_at,
        )
        for row in page
    ]
    return ActivityListResponse(
        items=items,
        next_cursor=page[-1].id if has_more and page else None,
    )
