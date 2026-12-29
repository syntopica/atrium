"""How many passes a text gets to stop changing."""

# shortcut: each pass hides one more of a chain of glued tokens, so a chain longer than
# this settles on a later call; raise it if a real record ever holds one.
REDACTION_PASS_LIMIT = 8
