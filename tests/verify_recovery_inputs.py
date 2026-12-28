"""Identify missing, extra or altered recovery inputs without displaying their contents."""

from recovery_inventory import recovery_inventory


def verify_recovery_inputs(root, expected):
    actual = recovery_inventory(root)
    for path in sorted(actual.keys() | expected.keys()):
        if actual.get(path) != expected.get(path):
            raise AssertionError(f"Recovery input mismatch: {path}")
