import time
import threading
from typing import Dict, Optional, Tuple, Any
from .models import Being
from .config import IDEMPOTENCY_TTL_SECONDS, BREED_IDEMPOTENCY_TTL_SECONDS

class BeingStore:
    def __init__(self):
        self._beings: Dict[str, Being] = {}
        self._locks: Dict[str, threading.RLock] = {}
        self._global_lock = threading.RLock()
        self._breed_keys: Dict[Tuple[str, str], Tuple[dict, float]] = {}
        self._replay_keys: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def _get_lock(self, being_id: str) -> threading.RLock:
        with self._global_lock:
            if being_id not in self._locks:
                self._locks[being_id] = threading.RLock()
            return self._locks[being_id]

    def create(self, owner_id: str) -> Being:
        b = Being(owner_id=owner_id)
        with self._global_lock:
            self._beings[b.id] = b
        return b

    def get(self, being_id: str) -> Optional[Being]:
        with self._global_lock:
            return self._beings.get(being_id)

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
            handler(being)
            return being

    def _cleanup_replay_expired(self, now: float):
        expired = [k for k, v in self._replay_keys.items() if now - v["timestamp"] > IDEMPOTENCY_TTL_SECONDS]
        for k in expired:
            self._replay_keys.pop(k, None)

    def replay_action(self, being_id: str, client_action_id: str, action_type: str, payload: dict):
        now = time.time()
        lock = self._get_lock(being_id)
        with lock:
            being = self.get(being_id)
            if being is None:
                raise KeyError("being not found")
            self._cleanup_replay_expired(now)
            cache_key = (being_id, client_action_id)
            from .being_state import ACTION_HANDLERS
            if action_type not in ACTION_HANDLERS:
                raise ValueError(f"unknown action type: {action_type}")
            if cache_key in self._replay_keys:
                entry = self._replay_keys[cache_key]
                if entry["type"] != action_type or entry["payload"] != payload:
                    return None, "conflict", False
                current = self.get(being_id)
                return current.model_copy(deep=True), "already_applied", True
            handler = ACTION_HANDLERS[action_type]
            handler(being)
            snapshot = being.model_copy(deep=True)
            self._replay_keys[cache_key] = {
                "type": action_type,
                "payload": payload,
                "being_snapshot": snapshot,
                "timestamp": now,
            }
            return snapshot, "applied", False

    def breed_idempotent(self, being_id: str, idem_key: str, breed_fn):
        now = time.time()
        expired = [k for k, (_, ts) in self._breed_keys.items() if now - ts > BREED_IDEMPOTENCY_TTL_SECONDS]
        for k in expired:
            self._breed_keys.pop(k, None)
        cache_key = (being_id, idem_key)
        if cache_key in self._breed_keys:
            result, _ = self._breed_keys[cache_key]
            return result, True
        lock = self._get_lock(being_id)
        with lock:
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
            self._replay_keys.clear()

store = BeingStore()
