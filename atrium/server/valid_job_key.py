"""Whether a value may name a record file."""

import re


def valid_job_key(value: object) -> bool:
    """Accept 32 lowercase hexadecimal digits and nothing else."""
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{32}", value) is not None
