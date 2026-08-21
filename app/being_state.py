"""
Derived state is earned, never set — bond/mood/hunger/counters are server-owned,
so a replayed action must re-derive, not re-assert.
"""
from .config import BOND_MAX, HUNGER_MAX, HUNGER_MIN, MOOD_MAX
from .models import Being

def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))

def apply_feed(being: Being) -> Being:
    # hunger_before influences bond (ordering observable)
    hunger_before = being.hunger
    new_hunger = _clamp(being.hunger - 20, HUNGER_MIN, HUNGER_MAX)
    # relief bonus: if was hungry (>50) extra bond
    bond_inc = 2 if hunger_before > 50 else 1
    new_bond = _clamp(being.bond + bond_inc, 0, BOND_MAX)
    being.hunger = new_hunger
    being.bond = new_bond
    being.feed_count += 1
    return being

def apply_playdate(being: Being) -> Being:
    hunger_before = being.hunger
    # hungry penalty: if hunger >50, less bond
    bond_inc = 1 if hunger_before > 50 else 2
    new_bond = _clamp(being.bond + bond_inc, 0, BOND_MAX)
    new_hunger = _clamp(being.hunger + 10, HUNGER_MIN, HUNGER_MAX)
    new_mood = _clamp(being.mood + 5, 0, MOOD_MAX)
    being.bond = new_bond
    being.hunger = new_hunger
    being.mood = new_mood
    being.playdate_count += 1
    return being

def apply_train(being: Being) -> Being:
    new_bond = _clamp(being.bond + 1, 0, BOND_MAX)
    new_hunger = _clamp(being.hunger + 15, HUNGER_MIN, HUNGER_MAX)
    new_mood = _clamp(being.mood + 1, 0, MOOD_MAX)
    being.bond = new_bond
    being.hunger = new_hunger
    being.mood = new_mood
    being.train_count += 1
    return being

ACTION_HANDLERS = {
    "feed": apply_feed,
    "playdate": apply_playdate,
    "train": apply_train,
}
EOF

cat > app/store.py <<'PY'
"""
Row-locked apply path for beings — thread-level lock per being_id mirrors
Postgres row-level locking intent. Also holds idempotency logs.
"""
import time
import threading
from typing import Dict, Optional, Tuple
from .models import Being
from .config import IDEMPOTENCY_TTL_SECONDS, BREED_IDEMPOTENCY_TTL_SECONDS

class BeingStore:
    def __init__(self):
        self._beings: Dict[str, Being] = {}
        self._locks: Dict[str, threading.RLock] = {}
        self._global_lock = threading.RLock()
        # breed idempotency: (being_id, idempotency_key) -> (result, timestamp)
        self._breed_keys: Dict[Tuple[str, str], Tuple[dict, float]] = {}
        # Note: replay idempotency log is NOT present in base — added in oracle

    def _get_lock(self, being_id: str) -> threading.RLock:
        with self._global_lock:
            if being_id not in self._locks:
                self._locks[being_id] = threading.RLock()
            return self._locks[being_id]

    # ---- CRUD ----
    def create(self, owner_id: str) -> Being:
        b = Being(owner_id=owner_id)
        with self._global_lock:
            self._beings[b.id] = b
        return b

    def get(self, being_id: str) -> Optional[Being]:
        with self._global_lock:
            return self._beings.get(being_id)

    def list_by_owner(self, owner_id: str):
        with self._global_lock:
            return [b for b in self._beings.values() if b.owner_id == owner_id]

    # ---- row-locked apply ----
    def apply_action(self, being_id: str, action_type: str) -> Being:
        lock = self._get_lock(being_id)
        with lock:
            being = self.get(being_id)
            if being is None:
                raise KeyError("being not found")
            from .being_state import ACTION_HANDLERS
            handler = ACTION_HANDLERS.get(action_type)
            if handler is None:
                raise ValueError(f"unknown action type: {action_type}")
            # re-derive, never set from client
            handler(being)
            # persist (in-memory already mutated)
            return being

    # ---- breed idempotency (ADR-0012 precedent) ----
    def breed_idempotent(self, being_id: str, idem_key: str, breed_fn):
        """
        If key seen and not expired, return previous result.
        Else execute breed_fn (which should be under row lock) and record.
        Same-key-different-payload is not applicable for breed (no payload diff check in base).
        """
        now = time.time()
        # cleanup expired lazily on access
        expired = [k for k, (_, ts) in self._breed_keys.items() if now - ts > BREED_IDEMPOTENCY_TTL_SECONDS]
        for k in expired:
            self._breed_keys.pop(k, None)

        cache_key = (being_id, idem_key)
        if cache_key in self._breed_keys:
            result, _ = self._breed_keys[cache_key]
            return result, True  # already applied

        lock = self._get_lock(being_id)
        with lock:
            # double-check under lock
            if cache_key in self._breed_keys:
                result, _ = self._breed_keys[cache_key]
                return result, True
            result = breed_fn()
            self._breed_keys[cache_key] = (result, now)
            return result, False

    def reset(self):
        with self._global_lock:
            self._beings.clear()
            self._locks.clear()
            self._breed_keys.clear()

store = BeingStore()
