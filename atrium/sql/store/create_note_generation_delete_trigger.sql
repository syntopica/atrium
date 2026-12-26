CREATE TRIGGER IF NOT EXISTS records_note_delete AFTER DELETE ON records
WHEN OLD.role = 'note' BEGIN
    UPDATE note_generation SET generation = randomblob(16) WHERE singleton = 1;
END
