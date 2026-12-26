-- Read again just before inference: a record that is gone, no longer eligible
-- or of an excluded conversation is not embedded.
SELECT record_id, source_sha256, text FROM records
WHERE record_id IN (SELECT value FROM json_each(?))
  AND role IN (SELECT value FROM json_each(?))
  AND conversation_id NOT IN (SELECT value FROM json_each(?))
ORDER BY length(text), record_id
