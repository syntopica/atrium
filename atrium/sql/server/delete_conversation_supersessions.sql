-- The marks these rows declared; the records chosen now insert theirs again.
DELETE FROM supersessions
WHERE superseded_by IN (SELECT record_id FROM records WHERE conversation_id = ?)
