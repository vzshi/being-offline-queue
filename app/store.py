"""
Row-locked apply path for beings — mirrors Postgres row-level locking.
"""
import time
import threading
from typing import Dict, Optional, Tuple
from .models import Being
from .config import BREED_IDEMPOTENCY_TTL_SECONDS

class BeingStore:
    def __init__(self):
        self._beings: Dict[str, Being] = {}
        self._locks: Dict[str, threading.RLock] = {}
        self._global_lock = threading.RLock()
        self._breed_keys: Dict[Tuple[str, str], Tuple[dict, float]] = {}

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

store = BeingStore()
