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

The report counts distinct record and revision pairs with outdated flags, pairs flagged by multiple requests, and flagged pairs that also received a helpful rating. The last two counts can overlap. Different requests may come from the same person or task. A helpful rating can refer to historical use or a different passage in the same revision.

The denominator is requests with explicit judgments. It excludes silent requests and citation observations. A preference counts the primary target once. Mixed relevance requires both helpful and irrelevant judgments on the same record and revision. An outdated first result is a review candidate. None of these counts establishes task success, recall, or permission to replace a passage. Keep the aggregate private and use [independent paired tasks](2026-12-31-memory-experiments.md) to evaluate task effects.

## Local support review

The CLI now shares the replay's proof evaluator. Run it explicitly against an admitted local index with a private JSON inventory on stdin.

```sh
atrium support --project . < inventory.json
uv run --extra server pytest -n0 -q tests/test_support_command.py tests/test_temporal_replay.py
```

This example uses a synthetic citation. Replace it with an indexed record ID, exact source revision and half-open offsets in the full redacted text. Supply the actual time this revision was observed, independently of when the claim took effect.

```json
{
  "effective_at": "2026-05-01T00:00:00Z",
  "known_at": "2026-06-01T00:00:00Z",
  "entries": {
    "original": {
      "passage": {"record_id": "example", "revision": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "start": 0, "end": 8},
      "observed": "2026-05-01T00:00:00Z",
      "effective": "2026-05-01T00:00:00Z",
      "expires": null,
      "withdrawn": null,
      "reviewed": true,
      "alternatives": []
    }
  },
  "corrections": [],
  "proposal": {"target": "original", "effective": "2026-05-01T00:00:00Z", "recorded": "2026-06-01T00:00:00Z", "withdrawn": null}
}
```

Use short lowercase labels beginning with a letter, followed by letters, digits or underscores, at most 48 characters total. The input limit is 262,144 characters, 256 unique passages and 256 existing corrections. Each correction uses the proposal shape. Set proposal to null for a snapshot alone. Reviewers supply the dates, dependency graph and decisions. Feedback never creates a correction.

For each derived entry, `[["original", "check"], ["backup"]]` means both original and check are required unless backup independently supports it. Each label must have an entry. Use null for an unknown observation or effective start. Unknown or future observations are omitted. Missing revisions, inadmissible roles, an impossible authorship date, out-of-project history, invalid spans, unsupported provenance for a synthesis and ungrounded cycles cannot establish support. Curated notes are shared. History requires the exact project workspace. This tool cannot recover missing historical revisions or independently verify the supplied dates.

The output includes the baseline states and an impact map of downstream labels to pairs of before and after states. The target itself is excluded from impact. With only the example entry the impact map is empty. No evidence text is returned. The tool writes no corrections and does not change retrieval.

### Prioritize a proposed correction

Use the [local support inventory](#local-support-review) above with a non-null proposal. Start in the project directory on a machine with the local index. Set the observation and effective dates for the decision you need to review. The command reads JSON from stdin and leaves the index and inventory unchanged.

```sh
atrium support --project . --review-plan < inventory.json
```

The optional `review_plan` groups labels alphabetically within each category. A null plan means the proposal is missing, inactive at the selected dates or aimed at a passage without established support. Check the target's baseline state and dates. An active plan with empty lists means the inventory yielded no candidates.

| Group | Reason to inspect it |
| --- | --- |
| `lost_support` | All previously valid routes now fail. Verify the claim before reusing it. Loss of support alone cannot establish that the claim is false. |
| `needs_evidence` | A supported claim becomes uncertain. Investigate missing revisions or unresolved alternatives. |
| `still_supported` | Another route keeps the claim grounded. Inspect the remaining sources with `--explain LABEL`. |
| `previously_unresolved` | The downstream claim was already unsupported or unknown. Check the original evidence separately. |
| `linked_chunks_only` | A supported inventory entry lies in a chunk linking to the target note, outside the declared dependency graph for this correction. Read the source before adding a dependency. |

For example, if a procedure requires a decision and a checklist requires the procedure, both can lose support. A second procedure with an independent valid source stays supported. A note that merely links to the decision can appear in the last group without affecting either procedure.

Link checks use the current local snapshot, even for historical dates. They examine the whole citing chunk and destination note within one provider. A link can fall outside the labeled span. Only observed, supported inventory entries can appear as link-only candidates. A non-note target yields no link suggestions. The `warnings` list reports invalid source paths or the 50-link scan limit. Use [backlinks](../retrieval.md#find-incoming-links) to discover notes outside the inventory. No passage text or paths appear in the plan.

The [repository replay](2026-12-31-local-reads.md#repository-link-replay) keeps each of 92 real links fixed and supplies three synthetic dependency graphs per link. The claim requires the target, has a second independent source, or has no declared dependency. All 276 classifications matched, including zero false losses among the 184 controls. This measures classification given reviewed relationships. It does not evaluate automatic extraction of dependencies.

### Which source keeps a claim supported?

Use `atrium support --project . --explain dual < inventory.json` with a reviewed entry named `dual`. This applies the [source tracking idea from LightRAG](../studies/2026-12-31-memory-capabilities.md#4-show-which-other-statements-a-correction-affects) to exact reviewed passages. If `dual` has alternatives `[["root"], ["sibling"]]` and the proposal invalidates the first of two eligible direct sources, its status stays supported. The added `proof` field shows the switch.

```json
{
  "before": {"dual": ["root"], "root": []},
  "after": {"dual": ["sibling"], "sibling": []}
}
```

Each list names all jointly required sources for that step. An empty list marks direct evidence. Follow the labels in the supplied inventory to see the exact revisions and spans. Shared sources appear once. The resolver selects one proof with the fewest dependency levels, breaking ties by input alternative order. It does not infer causation or rank source quality.

A null proof means no grounded proof was available for that label. Check `states` and `impact` for classifications. Unknown labels and future observations also return null. Without a proposal there is no `after`. Without `--explain` the report keeps its original shape.

### When did the support change?

The [Memvid and Memorx survey entries](../studies/2026-12-31-memory-capabilities.md#repository-inventory) suggested timeline inspection. Run either command with the reviewed inventory above and the label to inspect.

```bash
atrium support --project . --explain original --timeline known < inventory.json
atrium support --project . --explain original --timeline effective < inventory.json
```

- **Known** holds `effective_at` fixed and follows observations, recorded corrections and withdrawals from the claim's first observation through `known_at`.
- **Effective** holds `known_at` fixed and follows validity starts, expiries and applicable corrections from the claim's effective start through `effective_at`.

For example, a correction recorded on October 1 with effect from September 15 can change a September 20 decision. The knowledge timeline shows the switch on October 1. The effective timeline viewed on October 1 shows it on September 15. A viewer with a September knowledge cutoff sees no correction on either timeline.

The extra `timeline` array starts with the first in-range state and emits a row when the classification or the selected proof's direct evidence labels change. Each row has a UTC `at`, a `state` and sorted `sources`. Simultaneous events yield one row. An empty array means the label has no visible starting point in the requested interval. Only recorded corrections count. The separate proposal preview stays hypothetical.

This replays the supplied dates against revisions admitted by the current local index. It cannot restore a past index or certify that the inventory contains every historical source.
