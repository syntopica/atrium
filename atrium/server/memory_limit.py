"""Estimate the memory ceiling for a Linux service."""

import contextlib
import os
from pathlib import Path


def memory_limit() -> int | None:
    """Return the smaller of physical memory and available cgroup v2 limits."""
    bounds = []
    with contextlib.suppress(OSError, ValueError):
        bounds.append(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    root = Path("/sys/fs/cgroup")
    try:
        for line in Path("/proc/self/cgroup").read_text().splitlines():
            if line.startswith("0::/"):
                group = (root / line[4:]).resolve()
                while group.is_relative_to(root):
                    limit = group / "memory.max"
                    if limit.is_file() and (value := limit.read_text().strip()).isdigit():
                        bounds.append(int(value))
                    group = group.parent
    except OSError:
        pass
    return min(bounds, default=None)
