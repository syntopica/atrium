SELECT records.record_id FROM words JOIN records ON records.rowid = words.rowid WHERE words MATCH 'durable' ORDER BY 1
