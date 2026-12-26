"""One character of an unquoted value, for every rule that reads one."""

# A backslash belongs to the value unless it starts `\n`, `\r`, `\t`, `\"`, `\'` or `\\`.
UNQUOTED_VALUE_CHARACTER = r"(?:[^\s\"'`\\]|(?<=\\)[ \t]|\\(?![nrt\"'\\]))"
