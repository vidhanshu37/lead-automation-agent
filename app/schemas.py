from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


class Lead(BaseModel):
    event_id: str
    source: Literal["instagram", "website"]
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    instagram_handle: str | None = None
    message: str
    received_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))