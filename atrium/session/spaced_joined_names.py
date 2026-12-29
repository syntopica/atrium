"""Names kept outside a hidden value when spaces part them from their separator."""

from atrium.session.assigned_secret_keys import ASSIGNED_SECRET_KEYS

# An exact list, not a suffix: in ``V|Qx7paPassword = W`` the run before ``=`` is value.
SPACED_JOINED_NAMES = frozenset((*ASSIGNED_SECRET_KEYS, "secret", "token", "db_password"))
