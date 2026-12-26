CREATE TABLE IF NOT EXISTS note_generation (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    generation BLOB NOT NULL
)
