SELECT source_sha256, authored_at, text FROM records
WHERE record_id = ? AND role = 'synthesis'
