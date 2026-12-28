-- Only admitted conversational events in the cited episode can support a verbatim match.
SELECT record_id, source_sha256, instr(text, ?) - 1 AS start_offset
FROM records
WHERE record_id IN (SELECT value FROM json_each(?))
  AND conversation_id = ? AND role IN ('user', 'assistant')
ORDER BY event_index, record_id
