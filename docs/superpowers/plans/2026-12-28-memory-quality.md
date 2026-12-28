# Memory quality implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Protect captured and served evidence, prove recovery, make routing observable and measure better recall before switching defaults.

**Architecture:** Keep SQLite rebuildable and the registry independently recoverable. Keep experimental policies offline. Bind curated statements to revisions without writing the wiki.

**Tech Stack:** Python, SQLite, pytest, TypeScript and the existing Scribe test runner.

**Spec:** [Approved audit and acceptance cases](../../reviews/2026-12-28-memory-audit.md)

## Execution record

See the [synthetic and blind evaluation](../../evaluations/2026-12-28-context-policies.md), [recovery drill](../../operations.md), [routing diagnostics](../../monitoring.md) and [claim inspection](../../retrieval.md#trace-a-screened-claim). Real-corpus promotion, deployment and historical rewriting remain outside this run.

## Global Constraints

Use existing main checkouts. Preserve unrelated work. Synthetic fixtures only in tests. No production writes, private corpus exports, credential rotation, archive rewrites or new default ranking. Keep trust and erasure boundaries intact. All artifacts in English. Use exact path staging. Each task starts with a failing regression, ends with focused tests and a reviewed commit. The controller handles Atrium backlog and publication.

## Review Focus

- Password placeholders, references and prose survive a stronger explicit assignment rule.
- An omitted unique decision fails the recovery check even with a healthy SQLite file.
- A legacy server cannot provide an authoritative source timestamp.
- A useful second root and a valid paraphrase survive stricter selection.
- An old revision must not silently support a current claim.

---

### Task 1: Protect explicit password fields in both readers

Files: Atrium `atrium/session/redact_environment_secret_assignments.py`, `redact_named_secrets.py`, `redact_credential_flags.py`, focused helpers in that package, `tests/test_*password*.py` and relevant redaction tests. Scribe equivalents under `../scribe/scripts/lib/conversations/` including `ENVIRONMENT_PASSWORDS_TEST.ts`.

- [x] Assert synthetic literal values of lengths 1 through 64 including digitless ones disappear from MYSQL_PWD, PGPASSWORD, DB_PASSWORD assignments and explicit --password values. Preserve PWD, OLDPWD, references, placeholders, flags ending in -file or -stdin, and prose. Exercise CLI, structured/text MCP and prompt outputs with synthetic markers.
- [x] Reproduce failures using `uv run --no-sync pytest -q -k 'password or secret_boundary'` and Scribe focused tests.
- [x] Keep existing redact_sensitive_text and redactSensitiveText interfaces. Scope the change to explicit password syntax. Keep both redactors consistent, idempotent and compatible with existing fingerprints where appropriate.
- [x] Rerun tests and Scribe's pnpm check, commit by repo. Capture changes affect future exports only.

### Task 2: Prove recovery independently of SQLite

Files: `tests/test_memory_recovery.py`, new test fixture helpers, `docs/operations.md`. Consume existing sync and recovery interfaces unchanged.

- [x] Build a complete disposable restore from independent inputs with the original state unavailable. Assert matching saved records, revisions, aliases, decisions, withdrawals and hosted acknowledgement state after rebuild. Exercise interruptions around acknowledgement and omission of each unique input.
- [x] Run `uv run --no-sync pytest -q tests/test_memory_recovery.py` and observe detection of incomplete recovery.
- [x] Implement the independent inventory or verification helper(s) for the drill. Use actual supported rebuild/sync interfaces. Document scope, failure signals and operator recovery boundaries.
- [x] Verify with the same tests plus tests/test_hosted_durability.py and tests/test_server_rebuild.py. Commit only recovery files.

### Task 3: Report reader choice and prevent invisible query loss

Files: `atrium/hosted/hosted_context_answer.py`, `hosted_search_hits.py`, `atrium/context/run_context_cli.py`, status commands, server response, related routing helpers, `tests/test_hosted_answers.py`, `docs/monitoring.md`.

- [x] Test remote-only, local-only, unavailable server and unsupported requests. Capture actual outbound query lengths 4000 and 4001. A suffix beyond the limit requires explicit warning or refusal in both context and search.
- [x] Reproduce using `uv run --no-sync pytest -q tests/test_hosted_answers.py`.
- [x] Expose configured reader, actual route and fallback reason, local index availability, unknown source age unless authoritative. Distinguish stale sync from source age. Preserve existing status publish contract, local-only use, compatibility and server bounds. No new credentials or network for status.
- [x] Verify with hosted, status, CLI and MCP tests, document diagnostics and commit only routing files.

### Task 4: Evaluate and budget retrieval without changing defaults

Files: `atrium/context/linked_hits.py`, `ordered_candidates.py`, `retrieve_context.py`, new policy helpers, `benchmarks/memory_compare/`, `tests/test_context_policy.py`.

- [x] Assert a score-8 answer follows a score-9 hub within eight slots, later roots remain accessible, a known negative abstains, and incomplete reranking stays distinguishable from a true miss.
- [x] Run `uv run --no-sync pytest -q tests/test_context_policy.py` before and after the change.
- [x] Offer opt-in link diversity, abstention and supporting-text budgets independently in offline comparison. Pair questions and control, preserve scope, log cost and distinguish known negatives. Use fresh independent labels before any default change. Verify the blind comparison tests. Commit evaluation separately.

### Task 5: Trace claims and their validity

Files: `atrium/curate/`, `tests/test_claim_evidence.py`. Preserve the existing review-only workflow.

- [x] Write tests for a source revision change, absent source, changed decision and dated query at the boundary. Run `uv run --no-sync pytest -q tests/test_claim_evidence.py`.
- [x] Bind derived claims to available source identity, revision and excerpt. Expose traceability or explicit uncertainty, separate observation dates from validity, and preserve superseded evidence for historical queries. Do not infer a fact from dates alone.
- [x] Verify curation, supersession and focused tests. Commit the changes. Document any missing source inputs.

### Task 6: Verify and publish

- [x] Measure candidate and control on synthetic regressions. Reserve real acceptance for an independent question set, blind labels and equal budgets. Require no lost known answers on the fresh link set and report false positives, Hit@8 and p95.
- [x] Run `tadu doctor .`, `uv run --no-sync pytest -q`, Python and database gates, and review both diffs. Keep missing live acceptance open.
- [x] Push verified changes to main, compare heads to origin and preserve unrelated edits.
