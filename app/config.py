BOND_MAX = 100
HUNGER_MAX = 100
HUNGER_MIN = 0
MOOD_MAX = 100
DEFAULT_BOND = 50
DEFAULT_HUNGER = 50
DEFAULT_MOOD = 50

IDEMPOTENCY_TTL_SECONDS = 24 * 3600  # Q6 key expiry
BREED_IDEMPOTENCY_TTL_SECONDS = 24 * 3600
EOF

cat > app/models.py <<'PY'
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

class ActionPayload(BaseModel):
    # empty for now, extensible
    pass

class BreedRequest(BaseModel):
    name: Optional[str] = None
