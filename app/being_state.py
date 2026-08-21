"""
Derived state is earned, never set — bond/mood/hunger/counters are server-owned,
so a replayed action must re-derive, not re-assert.
"""
from .config import BOND_MAX, HUNGER_MAX, HUNGER_MIN, MOOD_MAX
from .models import Being

def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))

def apply_feed(being: Being) -> Being:
    hunger_before = being.hunger
    new_hunger = _clamp(being.hunger - 20, HUNGER_MIN, HUNGER_MAX)
    bond_inc = 2 if hunger_before > 50 else 1
    new_bond = _clamp(being.bond + bond_inc, 0, BOND_MAX)
    being.hunger = new_hunger
    being.bond = new_bond
    being.feed_count += 1
    return being

def apply_playdate(being: Being) -> Being:
    hunger_before = being.hunger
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
