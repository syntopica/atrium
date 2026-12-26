-- Rows are replaced by conversation id alone, so a writer asks who holds it first.
SELECT provider FROM records WHERE conversation_id = :conversation_id AND provider != :provider
UNION ALL
SELECT provider FROM conversation_revisions
WHERE conversation_id = :conversation_id AND provider != :provider
LIMIT 1
