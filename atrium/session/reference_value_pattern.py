"""A value that points at a secret, or stands for one, without being it."""

import re

# `.match` it where the value starts; a reference followed by more characters is not one.
REFERENCE_VALUE_PATTERN = re.compile(
    r"(?:op://[^\s\"'`\\]*|\$[A-Za-z_]\w*|\$\{\w*\}?\}?|\$\([^()\n]*\)|<[^<>\n]*>"
    r"|\{\{[^{}\n]*\}?\}?|\[REDACTED:[^\]\n]*\])"
    r"(?=$|\.?(?:\s|$)|[\"'`\\,;)\]}|&*>])"
)
