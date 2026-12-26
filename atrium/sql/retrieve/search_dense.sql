-- Ids and vectors only: a text here would hold every episode in memory. CROSS
-- JOIN keeps the scan on the vectors, never on every record.
SELECT v.record_id, v.vector
FROM vectors v
CROSS JOIN records r ON r.record_id = v.record_id
WHERE r.role IN (SELECT value FROM json_each(?)){scope}
