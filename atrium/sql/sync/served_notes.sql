SELECT DISTINCT provider, role, conversation_id, source_sha256
FROM records
WHERE role IN ('note', 'source')
ORDER BY provider, conversation_id
