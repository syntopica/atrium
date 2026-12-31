SELECT r.source_sha256, r.text, (r.role = 'note' OR (1 = 1{scope}))
FROM records AS r WHERE r.record_id = ?
