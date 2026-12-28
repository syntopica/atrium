# Long records and waiting clients

Keep the server settings unchanged. Two inference threads improved coverage in this local replay. They consumed 52% more process CPU time, increased single dense request p95 and still left one question per burst without any reranked passages. A separate four-thread run below uses the configured thread count. No production traffic was involved.

## End-to-end results

The [journal](2026-12-28-hosted-load.csv) records 40 loopback MCP requests in four paired blocks. Each request could score 32 candidates. A timeout counts as zero delivered scores. An incomplete ranking can still deliver evidence.

| Requests per setting | Scored, one thread | Scored, two threads | One thread p50 / p95 (s) | Two threads p50 / p95 (s) |
| --- | ---: | ---: | ---: | ---: |
| 4 dense, alone | 45 / 128 | 79 / 128 | 3.441 / 3.598 | 3.549 / 3.680 |
| 12 dense, three at once | 62 / 384 | 112 / 384 | 4.733 / 5.035 | 4.640 / 4.862 |
| 4 automatic, alone | 121 / 128 | 128 / 128 | 8.317 / 8.480 | 4.930 / 5.004 |

Two threads delivered 319 scores versus 228. The paired gains by block were 20, 20, 28 and 23. Four blocks offer little information about the tail. Each nearest-rank p95 here equals the maximum. Process CPU over the timed calls rose from 66.24 to 100.60 seconds. Peak process RSS was 3.53 and 3.43 GiB respectively. Median startup including model warm-up was 1.99 and 2.00 seconds. The 39 successful responses contained 624,000 evidence characters. Encoding their structured objects again with Python json.dumps produced 826,944 bytes including metadata.

### Where time went

For single automatic requests, median ONNX reranker inference fell from 8,120 to 4,766 ms. Tokenization took 29 and 40 ms, query embedding 132 and 89 ms, lexical work under 2 ms and scoped dense ranking under 1 ms. The corpus fits in memory. There were no curated links to expand. The sub-millisecond link and response preparation measurements cover that empty pass and the output filter. The serialization column times a separate local JSON encoding. Wall time includes the actual HTTP exchange.

In bursts, median successful queue wait was 3.46 s with one thread and 3.31 s with two. One thread returned three zero-score responses and one timeout. Two returned four zero-score responses. Every other dense response stopped early. Automatic requests completed all scores in zero of four and four of four cases respectively. A zero-score response retains the original retrieval order. Treat its relevance as unknown.

## Approximate replication

Use revision cd57923 with the server extra and cached models. Create a private disposable server with tests/engine_server.py. Import 40 synthetic history records with distinct station numbers and a repeated inspection log of 32 numbered circuits per record. The shortest indexed text was 2,872 characters. Embedding the 40 records took 81.44 seconds before the trial. Use demo project scope, eight slots and 16,000 evidence characters. Ask for the route of a different station per request. Number the records from 0 to 39. In each block use five successive stations in submission order, starting at 6, 11, 16 and 21 respectively. Keep the same station numbers in paired arms. The exact model inputs stay local.

Start a fresh EngineServer process per arm with ATRIUM_THREADS and the server thread setting both set to the arm size. Use one tokenizer and BLAS thread, offline model loading, a 480 CPU-second limit and a 4 GiB RSS watchdog. Run arms in order 1/2, 2/1, 2/1, 1/2. For each arm send a dense request, three simultaneous dense requests and one automatic request. Preserve the normal five and twenty second client budgets and the three and eight second reranking budgets. Exclude an initial pilot.

Time the lock acquisition, model and retrieval calls with a monotonic clock. Sum repeated stages per request. The slot is submission order, which can differ from queue order. Group CPU is recorded once per group. Empty cells on a timeout denote missing observations. The synthetic timing study has no relevance judgments and cannot measure answer gains. Repeat on a representative isolated host before changing defaults.

## Separate replay with the configured four threads

The [four-thread journal](2026-12-28-hosted-four.csv) repeats the same blocks later on the same host. Scheduling and load could differ. All eight isolated requests scored all 32 candidates. Single dense calls took 3.395 / 3.494 s at p50 / p95 and automatic calls took 2.902 / 2.988 s. In bursts, only one of twelve finished scoring. The longest waiter in each burst received evidence with zero scores. Bursts delivered 165 of 384 scores at 4.595 / 4.709 s. All twenty calls returned, with 161.95 process CPU seconds and 2.90 GiB peak RSS.

The next experiment should test whether reserving inference time for queued questions improves the worst served request. Preserve FIFO, withdrawal on timeout and the scored head. Compare complete answers, zero-score responses and tail latency against the unchanged scheduler before adoption.
