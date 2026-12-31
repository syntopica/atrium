# Hosted feedback and offline evaluation implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Collect hosted judgments and turn verified outcomes into private review and evaluation inputs.

**Architecture:** Keep receipts transient and judgments private. Review claims offline. Shadow ranking changes on independent evidence only.

**Tech Stack:** Python 3.11+, MCP, pytest.

**Spec:** [Retrieval feedback and temporal corrections](../specs/2026-12-30-retrieval-feedback.md)

## Global Constraints

Work on main. No production writes, private corpus in Git, raw text in feedback, automatic supersession or live ranking changes. Keep reserved data sealed. Use one unit per file. Run uv with --extra server.

## Review Focus

- Read-only keys must never write.
- No stale or cross-caller receipt can target a result.
- Batches and retry conflicts must be unambiguous.
- A claim can be challenged without discarding history.
- A replay must not learn from the same question it scores.

---

### Task 1: Hosted collection

Files in atrium/server/tools, atrium/server/feedback, atrium/server/{add_key,valid_key_event}.py, atrium/cli_parser/add_server_parser.py, tests/test_hosted_feedback.py and docs/retrieval.md.

- [ ] Write failing tests for permission isolation, expiry, retry, removal and no question storage. Run uv run --extra server pytest -n0 -q tests/test_hosted_feedback.py.
- [ ] Register feedback only when ATRIUM_FEEDBACK_DIR is configured. Require read and dedicated feedback permission. Attach random request_id to authorized hosted context via bounded per-app in-memory receipts with caller binding, 30 minute TTL and no text. Expose feedback(request_id, items) for 1–20 judgments. Reuse local validation and storage. Validate the whole batch before writing and return per-item statuses for conflicts. Support preferred over another returned result and missing with optional independently found record and revision. Treat those identifiers as unverified. Keep default responses unchanged.
- [ ] Verify focused tests and docs for opt-in, revocation, retention and deletion. Commit the hosted feature.

### Task 2: Automatic review queue and passage corrections

Files in atrium/feedback, tests/test_feedback_review.py and docs/retrieval.md.

- [ ] Write failing tests for automatic classification of private events, invalid evidence, historical lookup and reversal. Run uv run --extra server pytest -n0 -q tests/test_feedback_review.py.
- [ ] Implement python -m atrium.feedback.review DIRECTORY with optional --decisions FILE and --as-of DATE. Stream structured review candidates on stdout without free text. Read operator-reviewed JSONL decisions linked to an outdated event, exact revision and passage offsets, replacement record and revision, effective date and verification provenance. Support withdrawal. Never mutate the input or apply results online.
- [ ] Verify mixed directories, malformed input, repeated votes and changes across dates. Document usage and commit.

### Task 3: Offline paired evaluation

Files in benchmarks/feedback, tests/test_feedback_evaluation.py and docs/evaluations/2026-12-31-feedback.md.

- [ ] Write failing tests for independent labeled inputs, leakage rejection, rank metrics, abstention and bounded shadow reordering. Run uv run --extra server pytest -n0 -q tests/test_feedback_evaluation.py.
- [ ] Implement python -m benchmarks.feedback.evaluate for a private JSONL of reviewed cases. Require split isolation by project, source lineage, question and chronology, ignore silence and unverified labels. Compare baseline and a bounded offline adjustment from training judgments. Report paired recall, MRR, nDCG at 10, stale-first, abstention and p95 by language, intent and project. Expose uncertainty and block claims without independent evidence.
- [ ] Recompute the public 28-question validation CSV at its recorded depth across words, dense and fused. Report pooled misses and distinguish regression from independent validation. Run synthetic tests, document schemas, limits and promotion gates, commit.

## Release checks

Run uv run --extra server codeality-py gate, pnpm dlx @syntopica/db-quality@0.6.0 gate and tadu doctor . before publication. Verify origin/main. Keep deployment and promotion pending explicit authorization and prospective evidence.
