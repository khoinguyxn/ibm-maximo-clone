from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True, slots=True)
class AuditEvent:
    entity_type: Literal["contract", "release"]
    entity_id: int
    action: Literal["CREATE", "STATUS_CHANGE"]
    old_status: str | None
    new_status: str
    occurred_at: datetime
    utc_offset: int
