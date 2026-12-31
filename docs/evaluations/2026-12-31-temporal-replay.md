# Historical retrieval and correction impact

This offline experiment covers the [third and fourth capability tests](../studies/2026-12-31-memory-capabilities.md). It uses synthetic reviewed passages. It cannot reconstruct old indexes or change live results.

## What was known about May?

[Snapshot](../../benchmarks/temporal/snapshot.py) accepts two independent instants with UTC offsets. The effective instant selects the period in question. The knowledge instant limits observations and reviewed corrections. The fixture asks about May three times.

| Observer | Visible supported evidence for May |
| --- | --- |
| May | The original policy alone |
| June, at the retroactive correction | The replacement, its linked evidence and a synthesis supported by that link |
| July, at withdrawal of the correction and replacement | The original policy alone |

The replacement has its own observation and withdrawal bounds. Withdrawing a correction alone does not retract the replacement. Use half-open intervals. Never infer the effective date from discovery time. Unknown observations are omitted. An unknown effective start cannot establish support. [Candidate admission](../../benchmarks/temporal/admit_candidates.py) applies to an ordered inventory of exact passage references before the result limit. It does not rerun indexing, infer provenance or remove future information embedded in an incorrectly dated source.

## Which claims lose support?

[Preview](../../benchmarks/temporal/preview.py) compares support before and after a proposed verified correction. A reference consists of a record ID, revision and half-open redacted character span. Supply the reviewed observation time of this exact revision, including its dependencies. Use separate inventories for separate scopes. The operator must explicitly admit each independent root. An empty list of alternatives means direct evidence. Represent an unresolved dependency by a reference absent from the inventory.

Each alternative is a complete proof requiring every member. One intact alternative suffices. Circular references alone cannot establish support. Missing revisions remain unknown. The synthetic review produced two losses, one independently supported claim and three unresolved claims. The unrelated sibling and later observation stayed out of the preview. A separate control verifies that previously unsupported evidence is distinguishable from a new loss.

Run the checks from the repository root.

```sh
uv run --extra server pytest -n0 -q tests/test_temporal_replay.py tests/test_temporal_assertions.py tests/test_feedback_activity.py tests/test_feedback_review.py
```

## Measure collection separately

Use the following command on the private host with its configured directory. It validates each file through the existing review reader and prints only counts.

```sh
uv run --extra server python -m benchmarks.feedback.activity "$ATRIUM_FEEDBACK_DIR"
```

The denominator is requests with explicit judgments. It excludes silent requests and citation observations. A preference counts the primary target once. Mixed relevance requires both helpful and irrelevant judgments on the same record and revision. An outdated first result is a review candidate. None of these counts establishes task success, recall, or permission to replace a passage. Keep the aggregate private and use [independent paired tasks](2026-12-31-memory-experiments.md) to evaluate task effects.
