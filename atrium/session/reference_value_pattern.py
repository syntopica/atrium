"""A value that points at a secret, or stands for one, without being it."""

import re

# `.match` it where the value starts; a reference followed by more characters is not one.
# A password may open like `$word` and go on past a terminator, as in `$ecret&V`.
REFERENCE_VALUE_PATTERN = re.compile(
    r"(?:\$[A-Za-z_]\w*+(?=$|\.?(?:\s|$)|[\"'`\\\]}]|[&;*,)>|]++(?![A-Za-z0-9]))"
    r"|(?:op://[^\s\"'`\\]*|\$\{\w*\}?\}?|\$\([^()\n]*\)|<[^<>\n]*>"
    r"|\{\{[^{}\n]*\}?\}?|\[REDACTED:[^\]\n]*\])"
    r"(?=$|\.?(?:\s|$)|[\"'`\\,;)\]}|&*>]))"
)
