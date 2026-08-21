from fastapi import FastAPI, HTTPException, Header
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from .store import store
from .models import Being, BeingCreate, BreedRequest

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
        new_b = store.create(owner_id)
        return {"child_id": new_b.id, "parent_id": being_id}

    result, _ = store.breed_idempotent(being_id, idempotency_key, do_breed)
    return result

# ---- replay endpoint ----

class ReplayAction(BaseModel):
    clientActionId: str
    type: str
    payload: Dict[str, Any] = {}

class ReplayRequest(BaseModel):
    actions: List[ReplayAction]

class ReplayResult(BaseModel):
    clientActionId: str
    status: str
    being: Optional[Being] = None
    error: Optional[str] = None

class ReplayResponse(BaseModel):
    results: List[ReplayResult]

@app.post("/beings/{being_id}/actions/replay", response_model=ReplayResponse)
def replay_actions(
    being_id: str,
    req: ReplayRequest,
    owner_id: str = Header(..., alias="X-Owner-Id"),
):
    b = store.get(being_id)
    if not b:
        raise HTTPException(status_code=404, detail="being not found")
    _assert_owner(b, owner_id)
    results: List[ReplayResult] = []
    for act in req.actions:
        try:
            being_after, status, _ = store.replay_action(
                being_id, act.clientActionId, act.type, act.payload
            )
            if status == "conflict":
                results.append(
                    ReplayResult(
                        clientActionId=act.clientActionId,
                        status="conflict",
                        being=None,
                        error=f"clientActionId {act.clientActionId} already used with different payload",
                    )
                )
            else:
                results.append(
                    ReplayResult(
                        clientActionId=act.clientActionId,
                        status=status,
                        being=being_after,
                        error=None,
                    )
                )
        except ValueError as e:
            results.append(
                ReplayResult(
                    clientActionId=act.clientActionId,
                    status="failed",
                    being=None,
                    error=str(e),
                )
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="being not found")
    return ReplayResponse(results=results)
