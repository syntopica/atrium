-- Ordered by text length so each batch pads to a similar length.
SELECT record_id FROM records
WHERE role IN (SELECT value FROM json_each(?))
  AND record_id NOT IN (SELECT record_id FROM vectors)
ORDER BY length(text), record_id
