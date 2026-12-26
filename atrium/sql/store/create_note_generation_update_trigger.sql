CREATE TRIGGER IF NOT EXISTS records_note_update AFTER UPDATE ON records
WHEN NEW.role = 'note' OR OLD.role = 'note' BEGIN
    UPDATE note_generation SET generation = randomblob(16) WHERE singleton = 1;
END
