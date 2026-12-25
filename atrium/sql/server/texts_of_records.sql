SELECT record_id, source_sha256, text FROM records
WHERE record_id IN (SELECT value FROM json_each(?))
