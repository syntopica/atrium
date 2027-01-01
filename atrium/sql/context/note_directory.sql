SELECT record_id, text, conversation_id, source_sha256
FROM records INDEXED BY records_conversation
WHERE conversation_id >= ? AND conversation_id < ?
  AND provider = ? AND role = 'note'
ORDER BY conversation_id, rowid
LIMIT ? OFFSET ?
