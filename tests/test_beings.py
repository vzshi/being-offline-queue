from fastapi.testclient import TestClient
from app.main import app
from app.store import store

client = TestClient(app)

def setup_function():
    store.reset()

def test_create_and_get():
    r = client.post("/beings", json={"owner_id": "alice"})
    assert r.status_code == 200
    bid = r.json()["id"]
    r2 = client.get(f"/beings/{bid}")
    assert r2.status_code == 200
    assert r2.json()["bond"] == 50

def test_feed_increments():
    r = client.post("/beings", json={"owner_id": "alice"})
    bid = r.json()["id"]
    r = client.post(f"/beings/{bid}/actions/feed", headers={"X-Owner-Id": "alice"})
    assert r.status_code == 200
    data = r.json()
    assert data["feed_count"] == 1
    # bond mid-band so no clamp
    assert 0 < data["bond"] <= 100

def test_playdate_increments():
    r = client.post("/beings", json={"owner_id": "alice"})
    bid = r.json()["id"]
    r = client.post(f"/beings/{bid}/actions/playdate", headers={"X-Owner-Id": "alice"})
    assert r.status_code == 200
    assert r.json()["playdate_count"] == 1

def test_train_increments():
    r = client.post("/beings", json={"owner_id": "alice"})
    bid = r.json()["id"]
    r = client.post(f"/beings/{bid}/actions/train", headers={"X-Owner-Id": "alice"})
    assert r.status_code == 200
    assert r.json()["train_count"] == 1

def test_ownership_enforced():
    r = client.post("/beings", json={"owner_id": "alice"})
    bid = r.json()["id"]
    r = client.post(f"/beings/{bid}/actions/feed", headers={"X-Owner-Id": "bob"})
    assert r.status_code == 403

def test_breed_idempotency():
    r = client.post("/beings", json={"owner_id": "alice"})
    bid = r.json()["id"]
    h = {"X-Owner-Id": "alice", "Idempotency-Key": "k1"}
    r1 = client.post(f"/beings/{bid}/breed", json={}, headers=h)
    r2 = client.post(f"/beings/{bid}/breed", json={}, headers=h)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["child_id"] == r2.json()["child_id"]
