import uuid
from datetime import datetime

from pydantic import BaseModel


class ActivityLogResponse(BaseModel):
    id: int
    actor_id: uuid.UUID | None
    actor_name: str
    action: str
    entity_type: str
    entity_id: uuid.UUID
    metadata: dict
    created_at: datetime


class ActivityListResponse(BaseModel):
    items: list[ActivityLogResponse]
    next_cursor: int | None
