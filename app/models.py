from __future__ import annotations
import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

class Being(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    owner_id: str
    bond: int = 50
    hunger: int = 50
    mood: int = 50
    feed_count: int = 0
    playdate_count: int = 0
    train_count: int = 0
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    model_config = {"from_attributes": True}

class BeingCreate(BaseModel):
    owner_id: str

class BreedRequest(BaseModel):
    name: Optional[str] = None
