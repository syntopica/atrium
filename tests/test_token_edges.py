"""A vendor token is found whatever encoding or underscore touches it."""

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.session.redact_sensitive_text_once import _TOKEN_PATTERNS
from atrium.session.vendor_token_patterns import VENDOR_TOKEN_PATTERNS

_ALNUM = "aB3dE5fG7hJ9kL2mN4pQ6rS8tU1vW3xY5zA7bC9dE2fG4hJ6kL8mN1pQ3rS5tU7vW9xY2zA4bC6"
_HEX = "0123456789abcdef" * 8
_AGE = "QPZRY9X8GF2TVDW0S3JN54KHCE6MUA7L" * 2

# One invented token per prefixed shape, assembled so no scanner flags this file.
_SAMPLES = (
    "Bear" + "er " + _ALNUM[:24],
    "AK" + "IA" + "ABCDEFGHIJKLMNOP",
    "gh" + "p_" + _ALNUM[:36],
    "s" + "k-" + _ALNUM[:32],
    "xo" + "xb-" + _ALNUM[:24],
    "https:" + "//user:" + _ALNUM[:12] + "@db",
    "LS0tLS1" + "CRUdJT" + _ALNUM[:60],
    "sk_" + "live_" + _ALNUM[:24],
    "AI" + "za" + _ALNUM[:35],
    "SG" + "." + _ALNUM[:22] + "." + _ALNUM[:43],
    "pplx" + "-" + _ALNUM[:48],
    "pat" + _ALNUM[:14] + "." + _HEX[:64],
    "AGE-SECRET-" + "KEY-1" + _AGE[:58],
    "ey" + _ALNUM[:20] + ".ey" + _ALNUM[:20] + "." + _ALNUM[:16],
    "sg" + "p_" + _HEX[:40],
    "sl" + "." + (_ALNUM * 2)[:135],
    "github" + "_pat_" + (_ALNUM * 2)[:82],
    "gl" + "pat-" + _ALNUM[:20],
    "np" + "m_" + _ALNUM[:36],
    "h" + "f_" + ("abcdefgh" * 5)[:34],
    "do" + "p_v1_" + _HEX[:64],
    "shp" + "at_" + _HEX[:32],
    "lin" + "_api_" + _ALNUM[:40],
    "pypi-" + "AgEIcHlwaS5vcmc" + _ALNUM[:60],
    "PMAK" + "-" + _HEX[:24] + "-" + _HEX[:34],
    "12345678" + ":AA" + _ALNUM[:33],
    "cf" + "ut_" + _ALNUM[:50],
    "re" + "_" + _ALNUM[:8] + "_" + _ALNUM[8:32],
    "sb" + "p_" + _HEX[:40],
    "sb" + "_secret_" + _ALNUM[:31],
    "GOC" + "SPX-" + _ALNUM[:28],
    "ya" + "29." + _ALNUM[:60],
    "1/" + "/0" + _ALNUM[:40],
    "A" + "Q." + _ALNUM[:50],
    "wh" + "sec_" + _ALNUM[:32],
    "fc" + "-" + _HEX[:32],
    "MT" + _ALNUM[:24] + "." + _ALNUM[:6] + "." + _ALNUM[:38],
    "hooks.slack" + ".com/services/T0" + _ALNUM[:8] + "/B0" + _ALNUM[:8] + "/" + _ALNUM[:24],
)

_EDGES = (
    "",
    " ",
    r"line\n",
    r"line\t",
    r"line\r",
    "name%20",
    "name=3D",
    r"\x0a",
    r"\u000a",
    "\x1b[32m",
    r"\x1b[1;32m",
    "set",
    "token in new shell: set",
    r"line\nset",
    "(present",
    "url&4s",
    "_",
)

_PATTERNS = [
    pattern
    for pattern, _ in [*_TOKEN_PATTERNS, *VENDOR_TOKEN_PATTERNS]
    if "atrium_" not in pattern.pattern
]


@pytest.mark.parametrize("pattern", _PATTERNS, ids=lambda p: p.pattern[-30:])
def test_every_pattern_has_a_sample(pattern) -> None:
    assert any(pattern.search(f" {sample} ") for sample in _SAMPLES)


@pytest.mark.parametrize("before", _EDGES)
@pytest.mark.parametrize("sample", _SAMPLES, ids=lambda s: s[:8])
def test_a_token_is_redacted_after_any_left_edge(before: str, sample: str) -> None:
    for after in ("", "_", "_ here"):
        out = redact_sensitive_text(before + sample + after)
        assert "[REDACTED:" in out
        assert sample[-12:] not in out
        assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "text",
    [
        "task-management-system-design-doc",
        "risk-assessment-of-the-new-billing-flow",
        "BAKIAABCDEFGHIJKLMNOP",
    ],
)
def test_a_word_that_merely_contains_a_prefix_stays(text: str) -> None:
    assert redact_sensitive_text(text) == text
