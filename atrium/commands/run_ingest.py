"""The `ingest` handler of the atrium CLI."""

import sys
from pathlib import Path
from typing import Any

from atrium.erase.read_erased import read_erased
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.ingest.admission_tally import AdmissionTally
from atrium.ingest.canonical_workspace import canonical_workspace
from atrium.ingest.conversation_refusal import conversation_refusal
from atrium.ingest.ingest_transaction import ingest_transaction
from atrium.ingest.is_excluded_automation import is_excluded_automation
from atrium.ingest.manifest_refusal import manifest_refusal
from atrium.ingest.policy_sha256 import policy_sha256
from atrium.ingest.refuse_ingest import refuse_ingest
from atrium.ingest.rows_sha256 import rows_sha256
from atrium.ingest.sweep_proven_archive import sweep_proven_archive
from atrium.ingest.to_records import to_records
from atrium.ingest.workspace_aliases import workspace_aliases
from atrium.state.state_directory import state_directory
from atrium.store.other_provider_owner import other_provider_owner
from atrium.store.read_revisions import read_revisions
from atrium.store.revision import Revision
from atrium.store.upsert_revision import upsert_revision
from atrium.store.write_conversation import UNCHANGED, write_conversation


def run_ingest(index: Path, archive: Path, *, sweep: bool = True) -> int:
    """Index an archive, or change nothing at all.

    One transaction for the whole run. A malformed line partway through an
    archive must not leave the index holding half a revision: the previous
    behaviour committed each conversation as it went, so a mid-file failure left
    records written but unsearchable, and the operator saw an error next to an
    index that looked populated.

    An archive is a source's full export, so after ingesting it the index must
    hold exactly its conversations for the providers it carries: conversations
    deleted or redacted away upstream never appear in the new input, and only
    the sweep removes them. `--partial` opts out for deliberate slices.

    Only an export that proves its contents sweeps: a declared count matching
    what was read, unique conversation ids and no skipped artifact.

    A conversation whose derived rows hash to the revision stored for it is
    skipped before its stored text is read back. That read was most of the
    stage: on 2026-10-10 a refresh spent 3.6 minutes comparing 54,026
    conversations to write the rows of 6. Automation the pipeline produced
    itself (``is_excluded_automation``) reconciles to no rows, and its verdict is
    kept so the synthesis ingest can drop what was synthesized from it.
    """
    total = 0
    conversations = 0
    unchanged = 0
    excluded = 0
    tally = AdmissionTally()
    # Read once per pass, not once per conversation: it is a file on disk and
    # this loop runs 30,000 times.
    aliases = workspace_aliases()
    forgotten, erased = forgotten_ids(forget_ledger_file()), read_erased(state_directory())
    policy = policy_sha256(aliases, forgotten)
    manifest: dict[str, Any] = {}
    seen_by_provider: dict[str, set[str]] = {}
    delivered: set[str] = set()
    revisions_by_provider: dict[str, dict[str, Revision]] = {}
    with ingest_transaction(index, archive, manifest, sweep=sweep, policy=policy) as transaction:
        if transaction is None:
            print(
                "refused: the slice requires a full ingest of its generation first "
                "(also after an alias or forget ledger change)",
                file=sys.stderr,
            )
            return 5
        connection, stream = transaction
        for conversation in stream:
            conversations += 1
            conversation_id = conversation["id"]
            provider = conversation.get("source") or "unknown"
            refusal = conversation_refusal(conversation, delivered)
            if refusal:
                return refuse_ingest(connection, refusal)
            delivered.add(conversation_id)
            seen_by_provider.setdefault(provider, set()).add(conversation_id)
            if provider not in revisions_by_provider:
                revisions_by_provider[provider] = read_revisions(connection, provider)
            automation = is_excluded_automation(provider, conversation.get("workspace"))
            # An erased conversation stays out even of an archive that still holds it.
            records = (
                []
                if automation or conversation_id in erased
                else list(to_records(conversation, tally, aliases, forgotten))
            )
            excluded += automation
            revision = Revision(
                rows_sha256=rows_sha256(records),
                canonical_workspace=canonical_workspace(
                    conversation.get("workspace"),
                    aliases=aliases,
                    started_at=conversation.get("startedAt"),
                ),
                disposition="excluded_automation"
                if automation
                else ("indexed" if records else "empty"),
            )
            if revisions_by_provider[provider].get(conversation_id) == revision:
                unchanged += 1
                continue
            owner = other_provider_owner(connection, conversation_id, provider)
            if owner:
                reason = f"{owner} already holds conversation {conversation_id}, not {provider}"
                return refuse_ingest(connection, reason)
            written = write_conversation(connection, conversation_id, records)
            upsert_revision(connection, conversation_id, provider, revision)
            unchanged += written == UNCHANGED
            total += max(written, 0)
        refusal = manifest_refusal(manifest, conversations)
        if refusal:
            return refuse_ingest(connection, refusal)
        removed = (
            sweep_proven_archive(connection, manifest, seen_by_provider, policy) if sweep else 0
        )
    swept = f", {removed} absent removed" if removed else ""
    skipped = f", {unchanged} conversations unchanged" if unchanged else ""
    automation_note = f", {excluded} automation excluded" if excluded else ""
    print(
        f"  {conversations} conversations -> {total} records written at {index}"
        f"{skipped}{automation_note}{swept}"
    )
    for label, counts in (("admitted", tally.admitted), ("rejected", tally.rejected)):
        if counts:
            ranked = sorted(counts.items(), key=lambda item: -item[1])
            print(f"  {label}: " + ", ".join(f"{count:,} {name}" for name, count in ranked))
    return 0
