"""Protect import-time state resolution as well as individual test calls."""

pytest_plugins = (
    "isolate_collection",
    "isolated_home",
    "isolated_writer_state",
    "unverified_writers",
)
