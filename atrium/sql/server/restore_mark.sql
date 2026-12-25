-- The same winner as `store/insert_supersession`: the later, then the larger id.
INSERT INTO supersessions (record_id, superseded_by, at)
SELECT record_id, superseded_by, at FROM server_declarations
WHERE record_id = ?
ORDER BY coalesce(at, '') DESC, superseded_by DESC
LIMIT 1
