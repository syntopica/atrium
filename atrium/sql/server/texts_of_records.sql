-- Read again just before inference: a record that is gone or no longer eligible
-- is not embedded.
SELECT record_id, source_sha256, text FROM records
WHERE record_id IN (SELECT value FROM json_each(?))
  AND role IN (SELECT value FROM json_each(?))
ORDER BY length(text), record_id
