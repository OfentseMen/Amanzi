"""Shared leak-injection state, read by device_publisher.py and written by inject_leak.py.

This is deliberately just a JSON file rather than an API call: in Phase 1 the simulator is a
single local process and this is the simplest thing that lets a separate CLI command trigger a
leak in the running publisher, mirroring the public demo's "click a node to inject a leak"
interaction. This becomes a real API endpoint in a later phase without changing device_publisher's
downstream behavior at all.
"""
import json
from pathlib import Path

STATE_PATH = Path(__file__).parent / "leak_state.json"


def load():
    if not STATE_PATH.exists():
        return {}
    with open(STATE_PATH) as f:
        return json.load(f)


def save(leaks):
    with open(STATE_PATH, "w") as f:
        json.dump(leaks, f, indent=2)


def set_leak(node_id, area_m2):
    leaks = load()
    leaks[node_id] = area_m2
    save(leaks)


def clear_leak(node_id):
    leaks = load()
    leaks.pop(node_id, None)
    save(leaks)


def clear_all():
    save({})
