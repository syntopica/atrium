# Retrieval Feedback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Let a local agent rate a result or report a miss without changing retrieval.

**Architecture:** Join a request to the existing daily log. Publish one private immutable observation per target outside the index. Subsequent releases and evaluation gates are in the spec.

**Tech Stack:** Python 3.11+, MCP, pytest, local filesystem.

**Spec:** [Retrieval feedback and temporal corrections](../specs/2026-12-30-retrieval-feedback.md)

## Global Constraints

Local stdio only. Explicit ATRIUM_FEEDBACK_DIR. No raw text, archive edits, wiki writes or ranking changes. Use one unit per file. Work on main.

## Review Focus

- Yesterday's request remains rateable across UTC midnight.
- Unknown or duplicate result IDs cannot acquire a vote.
- Timeout responses cannot become negative examples.
- Concurrent retries cannot overwrite a judgment.
- An unavailable destination must leave retrieval usable.

---

### Task 1: Bind a judgment to returned evidence

**Files:** Modify `atrium/telemetry/query_event.py`. Create `atrium/feedback/find_request.py`, `atrium/feedback/judgment.py` and `tests/test_feedback_judgment.py`.

- [x] Write a parametrized test for yesterday, missing revision, wrong or duplicate ID, timeout, unknown request, valid miss and second-ranked result. Assert rank 2 and the logged source_sha256.
- [x] Run `uv run --extra server pytest -n0 -q tests/test_feedback_judgment.py` and observe missing module.
- [x] Preserve source_sha256 when present. Implement `find_request(state: Path, request_id: str) -> dict` for current and previous UTC mcp.context logs and `judgment(request: dict, rating: str, record_id: str | None) -> dict` with the spec fields. Fail closed on invalid targets.
- [x] Run the same command with `tests/test_query_log.py` added. Expect all green.
- [x] Commit with `git commit -m "Bind retrieval judgments to logged evidence revisions"` after staging these files.

### Task 2: Publish a local MCP observation

**Files:** Create `atrium/feedback/save_feedback.py`, `atrium/adapters/atrium_feedback.py`, `tests/test_feedback_tool.py`. Modify `atrium/adapters/mcp_server.py` and `docs/retrieval.md`.

- [x] Test the registered write tool against synthetic logs. Assert private files, no raw text, concurrent exact retries, conflicting retries, disabled storage and unchanged answers.
- [x] Run `uv run --extra server pytest -n0 -q tests/test_feedback_tool.py` and confirm missing tool.
- [x] Implement `save_feedback(directory: Path, event: dict) -> str` with atomic exclusive publication and `atrium_feedback(request_id: str, rating: Literal["helpful", "irrelevant", "outdated", "missing"], record_id: str | None = None) -> dict`. Return recorded or duplicate. Document retention and opt-in.
- [x] Run `uv run --extra server pytest -n0 -q tests/test_feedback_tool.py tests/test_mcp_context_service.py`. Expect all green.
- [x] Stage the listed files and commit with `git commit -m "Collect private local feedback through MCP"`.

## Release checks

Run `uv run --extra server pytest -q`, `uv run --extra server codeality-py gate`, `pnpm dlx @syntopica/db-quality@0.6.0 gate` and `tadu doctor .`. Verify main on origin. Keep the feature opt-in. Track subsequent releases separately before enabling automatic feedback.
