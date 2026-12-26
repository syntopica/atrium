"""A quoted value that, as a whole, points at a secret or stands for one."""

import re

# `.fullmatch` the text between the quotes. An ``op://`` path may hold spaces.
QUOTED_REFERENCE_PATTERN = re.compile(
    r"op://.*|\$[A-Za-z_]\w*|\$\{\w*\}|\$\([^()\n]*\)|<[^<>\n]*>|\{\{[^{}\n]*\}\}"
    r"|\[REDACTED:[^\]\n]*\]"
)
