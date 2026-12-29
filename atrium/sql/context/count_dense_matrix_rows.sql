-- How many rows context/dense_matrix_rows returns, to reserve their space once.
SELECT count(*)
FROM records r
JOIN vectors v ON v.record_id = r.record_id
WHERE r.role IN ({placeholders})
