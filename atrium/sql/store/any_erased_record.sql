-- One probe of the conversation index per erased id.
SELECT 1 FROM json_each(?) AS erased
WHERE EXISTS (SELECT 1 FROM records WHERE conversation_id = erased.value)
LIMIT 1
