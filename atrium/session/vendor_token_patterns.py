"""Credential shapes a vendor stamps with a fixed prefix, taken from gitleaks' rules.

The exporter's original six patterns let Stripe live keys, Google API keys,
Airtable tokens, an age secret key and JSON-escaped and base64 private keys
reach context output from curated notes
(gitleaks 8.30.1 over the served index, 2026-11-06). Each regex below follows
the gitleaks rule named beside it; only prefixed shapes are kept, because a
bare hex or base64 run is as often a hash or an id as a secret.
"""

import re
from collections.abc import Callable

from atrium.session.atrium_key_marker import atrium_key_marker
from atrium.session.atrium_key_pattern import ATRIUM_KEY_PATTERN
from atrium.session.token_left_edge import TOKEN_LEFT_EDGE
from atrium.session.token_right_edge import TOKEN_RIGHT_EDGE

VENDOR_TOKEN_PATTERNS: list[tuple[re.Pattern[str], str | Callable[[re.Match[str]], str]]] = [
    # a PEM block base64-encoded once more: "-----BEGIN" is "LS0tLS1CRUdJT"
    (re.compile(rf"L{TOKEN_LEFT_EDGE}S0tLS1CRUdJT[A-Za-z0-9+/=]{{40,}}"), "[REDACTED:private-key]"),
    # stripe-access-token
    (
        re.compile(
            rf"[sr]{TOKEN_LEFT_EDGE}k_(?:test|live|prod)_[A-Za-z0-9]{{10,99}}{TOKEN_RIGHT_EDGE}"
        ),
        "[REDACTED:token]",
    ),
    # gcp-api-key
    (re.compile(rf"A{TOKEN_LEFT_EDGE}Iza[\w-]{{35}}(?![A-Za-z0-9-])"), "[REDACTED:token]"),
    # sendgrid-api-token
    (re.compile(rf"S{TOKEN_LEFT_EDGE}G\.[A-Za-z0-9=_\-.]{{66}}"), "[REDACTED:token]"),
    # perplexity-api-key
    (re.compile(rf"p{TOKEN_LEFT_EDGE}plx-[A-Za-z0-9]{{48}}{TOKEN_RIGHT_EDGE}"), "[REDACTED:token]"),
    # airtable-personnal-access-token
    (
        re.compile(rf"p{TOKEN_LEFT_EDGE}at[A-Za-z0-9]{{14}}\.[a-f0-9]{{64}}{TOKEN_RIGHT_EDGE}"),
        "[REDACTED:token]",
    ),
    # age-secret-key
    (re.compile(r"AGE-SECRET-KEY-1[QPZRY9X8GF2TVDW0S3JN54KHCE6MUA7L]{58}"), "[REDACTED:secret]"),
    # jwt (header and payload both start with base64 '{"')
    (
        re.compile(
            rf"e{TOKEN_LEFT_EDGE}y[A-Za-z0-9]{{17,}}\.ey[A-Za-z0-9/\\_-]{{17,}}\."
            rf"[A-Za-z0-9/\\_-]{{10,}}={{0,2}}"
        ),
        "[REDACTED:token]",
    ),
    # sourcegraph-access-token (prefixed form only)
    (
        re.compile(
            rf"s{TOKEN_LEFT_EDGE}gp_(?:[a-fA-F0-9]{{16}}_|local_)?"
            rf"[a-fA-F0-9]{{40}}{TOKEN_RIGHT_EDGE}"
        ),
        "[REDACTED:token]",
    ),
    # dropbox-short-lived-api-token
    (re.compile(rf"s{TOKEN_LEFT_EDGE}l\.[A-Za-z0-9\-=_]{{135}}"), "[REDACTED:token]"),
    # github-fine-grained-pat
    (re.compile(rf"g{TOKEN_LEFT_EDGE}ithub_pat_\w{{82}}{TOKEN_RIGHT_EDGE}"), "[REDACTED:token]"),
    # gitlab-pat
    (re.compile(rf"g{TOKEN_LEFT_EDGE}lpat-[\w-]{{20}}{TOKEN_RIGHT_EDGE}"), "[REDACTED:token]"),
    # npm-access-token
    (re.compile(rf"n{TOKEN_LEFT_EDGE}pm_[A-Za-z0-9]{{36}}{TOKEN_RIGHT_EDGE}"), "[REDACTED:token]"),
    # huggingface-access-token
    (re.compile(rf"h{TOKEN_LEFT_EDGE}f_[A-Za-z]{{34}}{TOKEN_RIGHT_EDGE}"), "[REDACTED:token]"),
    # digitalocean-pat / -access-token / -refresh-token
    (
        re.compile(rf"d{TOKEN_LEFT_EDGE}o[opr]_v1_[a-f0-9]{{64}}{TOKEN_RIGHT_EDGE}"),
        "[REDACTED:token]",
    ),
    # shopify-access-token and siblings
    (
        re.compile(rf"s{TOKEN_LEFT_EDGE}hp(?:at|ca|pa|ss)_[a-fA-F0-9]{{32}}{TOKEN_RIGHT_EDGE}"),
        "[REDACTED:token]",
    ),
    # linear-api-key
    (
        re.compile(rf"l{TOKEN_LEFT_EDGE}in_api_[A-Za-z0-9]{{40}}{TOKEN_RIGHT_EDGE}"),
        "[REDACTED:token]",
    ),
    # pypi-upload-token
    (re.compile(rf"p{TOKEN_LEFT_EDGE}ypi-AgEIcHlwaS5vcmc[\w-]{{50,}}"), "[REDACTED:token]"),
    # postman-api-token
    (
        re.compile(rf"P{TOKEN_LEFT_EDGE}MAK-[a-f0-9]{{24}}-[a-f0-9]{{34}}{TOKEN_RIGHT_EDGE}"),
        "[REDACTED:token]",
    ),
    # atrium server key
    (ATRIUM_KEY_PATTERN, atrium_key_marker),
    # telegram-bot-api-token
    (
        re.compile(rf"[0-9]{TOKEN_LEFT_EDGE}[0-9]{{4,15}}:AA[A-Za-z0-9_-]{{33}}{TOKEN_RIGHT_EDGE}"),
        "[REDACTED:token]",
    ),
]
