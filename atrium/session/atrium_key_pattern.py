"""The shape of an atrium server key."""

import re

# Redacting when in doubt: no left boundary, because an encoding may end in a letter or digit
# (`%20`, `=3D`), and the whole run goes. The capital spares snake_case names; a random key lacks
# one 1 in 10^10.
ATRIUM_KEY_PATTERN = re.compile(r"atrium_(?=[a-z0-9_-]*[A-Z])[A-Za-z0-9_-]{43,}")
