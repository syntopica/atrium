-- Which database a counter belongs to. A rebuild or a restored file can reach
-- the same number as the index it replaces; its token differs.
CREATE TABLE IF NOT EXISTS dense_identity (
    k      INTEGER PRIMARY KEY CHECK (k = 1),
    token  TEXT NOT NULL
)
