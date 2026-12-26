-- The live recheck of one batch of matrix hits: still embedded, still eligible
-- and still inside the pass's scope. CROSS JOIN keeps the primary key driving.
SELECT r.record_id, r.text, r.conversation_id, r.source_sha256, r.authored_at, r.provider, r.role,
       v.vector
FROM vectors v
CROSS JOIN records r ON r.record_id = v.record_id
WHERE v.record_id IN ({placeholders})
  AND r.role IN (SELECT value FROM json_each(?)){scope}
