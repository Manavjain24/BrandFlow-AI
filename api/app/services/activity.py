"""Append-only activity recording (FR-LOG-1).

Called by services inside the same transaction as the change it describes
(architecture.md ADR-7) — never from middleware.
"""

import uuid

from sqlalchemy.orm import Session

from app.models import ActivityLog


def record(
    db: Session,
    *,
    brand_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    metadata: dict | None = None,
) -> None:
    db.add(
        ActivityLog(
            brand_id=brand_id,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            log_metadata=metadata or {},
        )
    )
