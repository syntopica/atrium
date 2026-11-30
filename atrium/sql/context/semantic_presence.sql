-- Whether one context pass has anything that earns a vector at all. The roles
-- arrive as one JSON array, as in embed/pending_vectors.
SELECT 1
FROM records r
WHERE r.role IN (SELECT value FROM json_each(?)){scope}
LIMIT 1
