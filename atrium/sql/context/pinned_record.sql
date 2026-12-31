SELECT record_id, text, conversation_id, source_sha256, authored_at, provider, role, workspace
FROM records
WHERE record_id = ? AND source_sha256 = ?
