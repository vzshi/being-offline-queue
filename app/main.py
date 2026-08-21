from fastapi import FastAPI, HTTPException, Header
from typing import Optional
from .store import store
from .models import Being, BeingCreate, BreedRequest
from .config import BOND_MAX

app = FastAPI(title="Being Offline Queue Demo")

@app.post("/beings", response_model=Being)
def create_being(payload: BeingCreate):
    b = store.create(payload.owner_id)
    return b

@app.get("/beings/{being_id}", response_model=Being)
def get_being(being_id: str):
    b = store.get(being_id)
    if not b:
        raise HTTPException(status_code=404, detail="being not found")
    return b

def _assert_owner(being: Being, owner_id: str):
    if being.owner_id != owner_id:
        raise HTTPException(status_code=403, detail="not owner")

@app.post("/beings/{being_id}/actions/feed", response_model=Being)
def action_feed(being_id: str, owner_id: str = Header(..., alias="X-Owner-Id")):
    b = store.get(being_id)
    if not b:
        raise HTTPException(status_code=404, detail="being not found")
    _assert_owner(b, owner_id)
    try:
        nb = store.apply_action(being_id, "feed")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return nb

@app.post("/beings/{being_id}/actions/playdate", response_model=Being)
def action_playdate(being_id: str, owner_id: str = Header(..., alias="X-Owner-Id")):
    b = store.get(being_id)
    if not b:
        raise HTTPException(status_code=404, detail="being not found")
    _assert_owner(b, owner_id)
    try:
        nb = store.apply_action(being_id, "playdate")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return nb

@app.post("/beings/{being_id}/actions/train", response_model=Being)
def action_train(being_id: str, owner_id: str = Header(..., alias="X-Owner-Id")):
    b = store.get(being_id)
    if not b:
        raise HTTPException(status_code=404, detail="being not found")
    _assert_owner(b, owner_id)
    try:
        nb = store.apply_action(being_id, "train")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return nb

# ADR-0012 precedent: idempotency-key for POST /breed
@app.post("/beings/{being_id}/breed")
def breed_being(
    being_id: str,
    payload: BreedRequest,
    owner_id: str = Header(..., alias="X-Owner-Id"),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    b = store.get(being_id)
    if not b:
        raise HTTPException(status_code=404, detail="being not found")
    _assert_owner(b, owner_id)
    if not idempotency_key:
        raise HTTPException(status_code=400, detail="Idempotency-Key required")

    def do_breed():
        # Simplified breed: just returns new being id, does not consume bond for demo
        # In real app would check BOND_MAX etc.
        new_b = store.create(owner_id)
        return {"child_id": new_b.id, "parent_id": being_id}

    result, was_cached = store.breed_idempotent(being_id, idempotency_key, do_breed)
    # Return same result for replay
    return result
