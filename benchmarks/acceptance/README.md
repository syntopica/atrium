# Acceptance set

"Better than memstore" becomes a number only against questions whose correct
answers a human has confirmed. The 365/389-pair sets used during design were
machine-extracted; they shaped the architecture but are not valid for
production decisions -- the extractor favors questions that share words with
their answers, which is exactly the variable under test.

## What a labeled pair is

One line of `labeled.jsonl`:

```json
{"question": "por que se revirtio WAL",
 "answer_conversation_id": "<id of the conversation that answers it>",
 "strata": ["es", "conversation", "overlap"],
 "notes": "optional"}
```

The answer is a conversation id (from `atrium search` output), not a record id:
judging at record granularity punishes retrieval for returning a different but
equally correct passage of the same conversation.

## Strata

Label each question with one tag from each group, and keep the set roughly
balanced across them:

- Language: `es` | `en`
- Where the answer lives: `conversation` | `note`
- Lexical relation: `overlap` (question shares informative words with the
  answer) | `no-overlap` (it shares none -- the class where lexical retrieval
  scores 0% and only the dense lane can work). Aim for at least 12
  `no-overlap` questions; they are the hardest to write and the whole reason
  the dense lane exists.
- Age: `recent` (this month) | `old` (anything earlier), so recency bias in
  ranking shows up.

## How to label

1. Write a question you actually remember the answer to.
2. Find the conversation that answers it: `atrium search "..." --limit 10`
   (try `--words`, `--dense` and `--substring`; the point is finding the true
   answer, not testing a lane).
3. If no lane finds it, locate it in the archive by other means (grep the
   export) -- a question retrieval cannot find yet is the most valuable kind.
   Do not drop it.
4. Append the line to `labeled.jsonl`.

Target: 60+ questions. `candidates.jsonl` holds unlabeled drafts to react to
-- rewrite them in your own words rather than accepting them as-is, because
questions phrased by the same model that wrote the corpus summaries
overestimate retrieval.

## Compare a hosted server with local retrieval

Run from the repository root with the Atrium dependencies installed. Use a private JSONL file with the fields above. Include other equally valid source ids in `also_answers`. Matches listed only under `partial` receive no credit. The program sends the question text to the selected server, so first check the destination and permission to use the question set there.

```sh
python benchmarks/acceptance/compare_server.py LABELED.jsonl https://memory.example.com
python benchmarks/acceptance/compare_server.py LABELED.jsonl https://memory.example.com --parallel 2
```

Omit the address to use the URL from the current instance's `connect.json`. Provide a key with `read` through the hidden prompt, standard input or `ATRIUM_SERVER_KEY`. The program ignores any stored sync key. It sends a stateless MCP request with both JSON and event-stream accept types. The sync client only requests JSON and uses a different response format.

Each side gets eight evidence slots, 16,000 characters and no project restriction. The comparison uses the same source identity and eight-result rule as `memory_compare/score_query.py`. It strips a leading `synthesis/` from a returned conversation id and accepts exact note paths. It counts local answers from the resident service and from the in-process index separately, bypassing the normal local query logger. The server still records access metadata.

`lost` counts questions answered locally that missed on the server. `gained` counts the reverse. Check held-back records, forgotten corrections, unreviewed memories, model availability and different processor speeds before interpreting a gap. Server errors count as misses. Degraded and truncated replies are scored with their returned evidence and counted separately.

After one unmeasured server request, client timings include connection setup. The median and 95th percentile use nearest rank. Exit 1 means more than two losses, a 95th percentile above five seconds (eight with two workers), or every server request failed. Exit 2 means invalid input, connection settings or a local reference that lacks vectors, a complete rerank or a healthy response. Only aggregate counts and timings are printed.
