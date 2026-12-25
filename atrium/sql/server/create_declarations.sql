-- Every supersession the served records declare, so that a mark whose winner
-- goes can fall back to the next one without reading the registry.
CREATE TABLE IF NOT EXISTS server_declarations (
    conversation_id TEXT NOT NULL,
    record_id       TEXT NOT NULL,
    superseded_by   TEXT NOT NULL,
    at              TEXT
)
