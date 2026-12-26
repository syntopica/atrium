SELECT conversation_id, title, text, source_sha256
FROM records
WHERE role = 'note' AND (provider = 'brain' OR provider GLOB 'brain-*')
ORDER BY conversation_id, event_index
