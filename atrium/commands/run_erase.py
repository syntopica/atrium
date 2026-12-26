"""The `erase` handler of the atrium CLI."""

import json
from pathlib import Path

from atrium.erase.archive_generation import archive_generation
from atrium.erase.erase_lock_file import erase_lock_file
from atrium.erase.erased_curation_candidates import erased_curation_candidates
from atrium.erase.erased_record_files import erased_record_files
from atrium.erase.finish_erasure import finish_erasure
from atrium.erase.hold_locks import hold_locks
from atrium.erase.pending_erasures import pending_erasures
from atrium.erase.read_erasure_plan import read_erasure_plan
from atrium.state.state_directory import state_directory
from atrium.synthesize.default_registry import default_registry


def run_erase(index: Path, plan_path: Path | None, archive: Path, *, apply: bool) -> int:
    """Remove what Atrium derived from the conversations an applied plan erased.

    The raw rows go with the next full ingest of the new generation anyway; the
    synthesis does not, because the registry still holds it and a session record
    exists before its conversation is archived, so absence cannot say "erased".

    Refuses an index other than the configured instance's: the registry,
    curation and matrix are that instance's, and erasing them against another
    index would leave the live one able to serve the text. Reports first and
    writes only with ``apply``, and only when the configured archive -- the one
    the next ingest reads -- names the plan's target generation as its own or
    an ancestor: an archive still holding the conversation would bring it back,
    and get it re-synthesized. Writes holding the erase lock exclusively, which
    every writing command takes shared, then the refresh and synthesis locks. A
    run that does not complete stays pending and exits 4; running it again,
    with or without the plan, finishes it. The erased conversation ids are also
    kept for good, so a live session's hook cannot record one back later.
    """
    instance = state_directory()
    if index.resolve() != (instance / "index.sqlite3").resolve():
        print(f"refused: {index} is not the index of the configured instance {instance}")
        return 2
    if plan_path is None:
        targets = pending_erasures(instance)
    else:
        plan = read_erasure_plan(plan_path)
        targets = {plan.to_generation_id: frozenset(plan.conversation_ids)}
    if not targets:
        print(json.dumps({"pending_erasures": [], "applied": False}))
        return 0
    registry = default_registry()
    status = 0
    for generation, conversation_ids in targets.items():
        report: dict[str, object] = {"conversations": len(conversation_ids), "applied": False}
        if not apply:
            files, unreadable = erased_record_files(registry, conversation_ids)
            candidates, _ = erased_curation_candidates(instance / "curation", conversation_ids)
            report["record_files"] = len(files)
            report["curation_candidates"] = len(candidates)
            if unreadable:
                report["unreadable"] = [str(path) for path in unreadable]
            if pending := pending_erasures(instance):
                report["pending_erasures"] = sorted(pending)
            print(json.dumps(report, sort_keys=True))
            continue
        try:
            with hold_locks(
                [erase_lock_file(instance), instance / "refresh.lock", registry / "synthesis.lock"]
            ):
                # Read under the locks: the archive can be replaced until then.
                generations = archive_generation(archive)
                if generation not in generations:
                    print(json.dumps(report, sort_keys=True))
                    print(
                        f"refused: {archive} descends from {generations or 'no named generation'}, "
                        f"which does not include the plan's target {generation!r}"
                    )
                    return 1
                report |= finish_erasure(index, instance, registry, generation, conversation_ids)
        except BlockingIOError:
            print(
                "refused: a writer, a refresh or a synthesis pass holds the instance; "
                "run again after it"
            )
            return 3
        report["applied"] = True
        print(json.dumps(report, sort_keys=True))
        if "unreadable" in report:
            print("incomplete: fix or remove the unreadable files, then run erase again")
            status = 4
        elif generation in pending_erasures(instance):
            print(
                "incomplete: a reader kept the WAL from truncating; run erase again once it is idle"
            )
            status = 4
    return status
