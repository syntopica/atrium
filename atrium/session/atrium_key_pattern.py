"""The run that may hold an atrium server key; `atrium_key_marker` decides whether it does."""

import re

# No left boundary, because an encoding may end in a letter or digit (`%20`, `=3D`), and the
# whole run goes. One pass over the run: a lookahead was quadratic on a repeated prefix.
ATRIUM_KEY_PATTERN = re.compile(r"atrium_[A-Za-z0-9_-]*+")
