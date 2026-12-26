CREATE TRIGGER IF NOT EXISTS records_note_insert AFTER INSERT ON records
WHEN NEW.role = 'note' BEGIN
    UPDATE note_generation SET generation = randomblob(16) WHERE singleton = 1;
END
