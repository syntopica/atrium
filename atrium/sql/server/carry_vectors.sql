-- A vector follows its record only while the text it was computed from is the
-- same and the rebuilt role still earns one.
INSERT INTO main.vectors (record_id, vector)
SELECT v.record_id, v.vector
FROM old.vectors AS v
JOIN old.records AS o ON o.record_id = v.record_id
JOIN main.records AS n ON n.record_id = v.record_id AND n.text = o.text
WHERE n.role IN (SELECT value FROM json_each(?))
