SELECT conversation_id FROM records
WHERE record_id IN (SELECT value FROM json_each(?))
  AND conversation_id LIKE 'synthesis/%'
UNION
SELECT conversation_id FROM records
WHERE conversation_id IN (SELECT 'synthesis/' || value FROM json_each(?))
