-- The policy the last full ingest applied to every conversation. One row at
-- most. A slice reconciles only what it carries, so it is refused when the
-- aliases or the forget ledger no longer match this.
CREATE TABLE IF NOT EXISTS applied_policy (
    singleton      INTEGER PRIMARY KEY CHECK (singleton = 1),
    policy_sha256  TEXT NOT NULL
)
