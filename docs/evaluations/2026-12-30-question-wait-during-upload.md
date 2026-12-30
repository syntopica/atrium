# How long a question waits while an upload is embedded (2026-12-30)

**Decision.** The server keeps embedding a received record with the engine lock
held. With the longest records the model reads, no question passed its limit. The
tightest case leaves 0.36 seconds, and a host with more work than cores uses that up.

## Method

A throwaway server on the host that runs the hosted memory, with the same limits
of four cores, the current code and invented text only. It holds 20,000 vectors.
One client asks again and again while the server embeds an upload. Records have
120 or 1,800 random words. The long ones fill the 2,048 tokens where the model
cuts a text. In the local index 1.9 % of the texts with a vector are that long, and
half have fewer than 500 tokens.

`dense` is the search of the prompt hooks: its question may wait 5 seconds.
`auto` may wait 20. The variant embeds outside the lock on one or two threads and
takes the lock only to check the text again and write. Load was 10 to 25 on 32
cores, so the host was not idle. An idle one can only be faster.

## Results

Each cell gives one figure per round: three rounds with the lock, two of each variant.

| Upload of 1,800 words    | With the lock (today) | Outside, 1 thread | Outside, 2 threads |
| ------------------------ | --------------------: | ----------------: | -----------------: |
| `dense`, median seconds  |      4.43, 4.55, 4.57 |        2.86, 3.19 |         3.20, 3.26 |
| `dense`, longest         |      4.60, 4.60, 4.58 |        3.25, 3.28 |         3.33, 3.39 |
| `dense`, scored of 32    |      31.7, 20.7, 24.0 |        31.9, 30.5 |         26.1, 24.0 |
| `auto`, median seconds   |      4.33, 4.63, 4.95 |        2.93, 3.33 |         3.78, 4.60 |
| `auto`, longest          |      4.47, 4.64, 5.12 |        3.92, 4.45 |         4.16, 4.86 |
| Seconds for one record   |            2.3 to 2.9 |      11.4 to 13.3 |        9.1 to 11.4 |

- No question failed in any of these runs, and without an upload one takes 1.2 to
  1.5 seconds.
- With 100,000 vectors and the lock, `dense` took 4.58 seconds (longest 4.64) and
  scored 9 to 13 of 32 passages. That run reached its time limit before `auto`.
- With records of 120 words the variants change little: `dense` 2.02 to 2.32
  seconds with the lock, 1.80 to 2.31 on one thread.
- Peak memory is the same, 2.2 to 2.3 GB.
- A `dense` question that waits scores fewer passages, so its answer can be worse
  without any error.

Embedding outside the lock saves about 1.5 seconds per question on the longest
records and keeps more passages scored. It also takes four to five times as long
per record while questions keep coming, so more questions meet an upload. With no
failure to repair and so few long records, that is not worth a second model
running beside every question.

## When this would change

On the same host at a load of 30 to 45, during the nightly backup, 7 of 12 `dense`
questions passed their limit with 5,000 vectors and records of 1,800 words. None
failed with 120 words. That was one short run and the variant was not measured
there. If prompt hooks lose answers at such times, compare it under that load first,
or keep uploads away from the backup.

Nothing was changed on the running service.
