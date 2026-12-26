"""How much of an unquoted value is read to judge it; a redacted one still goes whole."""

# Judging every value to the end of its run was quadratic: each `token=` inside it read it again.
JUDGED_VALUE_MAX_LENGTH = 256
