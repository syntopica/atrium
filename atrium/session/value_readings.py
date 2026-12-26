"""The ways to read an unquoted value: any of them may be the credential."""

import re


def value_readings(value: str) -> tuple[str, str, str]:
    r"""Return ``value`` whole, up to a shell escape and up to what is joined to it.

    The whole may read as code only because of what follows, as in ``V\;x``, ``V)&x``
    or ``V,KEY=$(cat f)``. A call keeps its bracket: ``f()`` is read as ``f(``.
    """
    joined = re.search(r"[;&|,)\]]|/(?=--|curl\Z|[A-Za-z_][\w-]{0,64}[=:])", value)
    return value, value.partition("\\")[0], value[: joined.start()] if joined else value
