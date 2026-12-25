-- The episodes the index serves. The synthesis ingest keeps automation out, but
-- a verdict written since its last pass counts too.
SELECT record_id, source_sha256, workspace
FROM records
WHERE provider = 'synthesis'
    AND substr(conversation_id, length('synthesis/') + 1) NOT IN (
        SELECT conversation_id FROM conversation_revisions
        WHERE disposition = 'excluded_automation'
    )
ORDER BY source_sha256
