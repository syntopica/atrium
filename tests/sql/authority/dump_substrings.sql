SELECT records.record_id FROM substrings JOIN records ON records.rowid = substrings.rowid WHERE substrings MATCH 'urabl' ORDER BY 1
