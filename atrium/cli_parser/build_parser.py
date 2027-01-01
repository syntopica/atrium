"""Build the atrium parser: one flat registration per subcommand, in help order."""

import argparse
from importlib.metadata import version
from pathlib import Path

from atrium.cli_parser.add_compact_parser import add_compact_parser
from atrium.cli_parser.add_connect_parser import add_connect_parser
from atrium.cli_parser.add_context_parser import add_context_parser
from atrium.cli_parser.add_curate_cluster_parser import add_curate_cluster_parser
from atrium.cli_parser.add_curate_extract_parser import add_curate_extract_parser
from atrium.cli_parser.add_curate_neighbours_parser import add_curate_neighbours_parser
from atrium.cli_parser.add_curate_propose_parser import add_curate_propose_parser
from atrium.cli_parser.add_curate_publishable_parser import add_curate_publishable_parser
from atrium.cli_parser.add_doctor_parser import add_doctor_parser
from atrium.cli_parser.add_erase_parser import add_erase_parser
from atrium.cli_parser.add_file_context_parser import add_file_context_parser
from atrium.cli_parser.add_forget_parser import add_forget_parser
from atrium.cli_parser.add_gaps_parser import add_gaps_parser
from atrium.cli_parser.add_ingest_notes_parser import add_ingest_notes_parser
from atrium.cli_parser.add_ingest_pages_parser import add_ingest_pages_parser
from atrium.cli_parser.add_ingest_parser import add_ingest_parser
from atrium.cli_parser.add_local_reads import add_local_reads
from atrium.cli_parser.add_navigate_parser import add_navigate_parser
from atrium.cli_parser.add_parity_parser import add_parity_parser
from atrium.cli_parser.add_prepare_context_parser import add_prepare_context_parser
from atrium.cli_parser.add_recall_parser import add_recall_parser
from atrium.cli_parser.add_record_codex_parser import add_record_codex_parser
from atrium.cli_parser.add_record_session_parser import add_record_session_parser
from atrium.cli_parser.add_rekey_synthesis_parser import add_rekey_synthesis_parser
from atrium.cli_parser.add_remember_parser import add_remember_parser
from atrium.cli_parser.add_repair_index_parser import add_repair_index_parser
from atrium.cli_parser.add_review_parser import add_review_parser
from atrium.cli_parser.add_search_parser import add_search_parser
from atrium.cli_parser.add_serve_context_parser import add_serve_context_parser
from atrium.cli_parser.add_server_parser import add_server_parser
from atrium.cli_parser.add_status_parser import add_status_parser
from atrium.cli_parser.add_sync_parser import add_sync_parser
from atrium.cli_parser.add_synthesis_parser import add_synthesis_parser
from atrium.cli_parser.add_synthesize_parser import add_synthesize_parser
from atrium.cli_parser.describe_commands import describe_commands


def build_parser(
    state: Path, archive: Path, refresh_stamp: Path, description: str | None
) -> argparse.ArgumentParser:
    """Build the parser every adapter shares; paths are resolved by the caller."""
    parser = argparse.ArgumentParser(
        prog="atrium",
        description=description,
        epilog="Start with atrium context for project evidence. Run atrium COMMAND --help "
        "for inputs or atrium server key --help for nested actions. "
        "See docs/cli.md for the full reference and docs/agents.md for workflows.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('atrium')}")
    parser.add_argument(
        "--index",
        type=Path,
        default=state / "index.sqlite3",
        help="SQLite index for local operations. Place before the command",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    add_ingest_parser(subcommands)
    add_ingest_notes_parser(subcommands)
    add_ingest_pages_parser(subcommands)
    subcommands.add_parser("embed", help="Embed semantic-layer records that lack a vector")
    add_synthesize_parser(subcommands)
    subcommands.add_parser("ingest-synthesis", help="Index every synthesis record in the registry")
    subcommands.add_parser(
        "curate-screen",
        help="Screen the synthesis registry into a deterministic claim candidate ledger",
    )
    evidence = subcommands.add_parser(
        "curate-evidence",
        help="Check one screened claim against its indexed sources and latest correction",
    )
    evidence.add_argument("candidate_id", help="Claim identifier from the screening ledger")
    evidence.add_argument(
        "--as-of", help="ISO timestamp with timezone for the correction comparison"
    )
    add_curate_extract_parser(subcommands)
    reproject = subcommands.add_parser(
        "curate-reproject", help="Refresh claim project names from the index without a model"
    )
    reproject.add_argument("--apply", action="store_true", help="Rewrite the claims ledger")
    add_curate_cluster_parser(subcommands)
    add_curate_neighbours_parser(subcommands)
    add_curate_publishable_parser(subcommands)
    add_curate_propose_parser(subcommands)
    subcommands.add_parser(
        "session-stop",
        help="Claude Code Stop hook decision: refuse the stop when the session owes a record",
    )
    add_record_session_parser(subcommands)
    add_record_codex_parser(subcommands)
    add_remember_parser(subcommands)
    add_doctor_parser(subcommands, archive)
    add_parity_parser(subcommands)
    add_rekey_synthesis_parser(subcommands, archive)
    add_erase_parser(subcommands)
    add_forget_parser(subcommands)
    add_repair_index_parser(subcommands)
    add_compact_parser(subcommands)
    add_search_parser(subcommands)
    add_local_reads(subcommands)
    add_navigate_parser(subcommands)
    add_prepare_context_parser(subcommands)
    add_context_parser(subcommands)
    add_serve_context_parser(subcommands)
    add_recall_parser(subcommands, archive, refresh_stamp)
    add_file_context_parser(subcommands)
    add_gaps_parser(subcommands)
    add_status_parser(subcommands, archive, refresh_stamp)
    add_synthesis_parser(subcommands)
    add_server_parser(subcommands)
    add_review_parser(subcommands)
    add_connect_parser(subcommands)
    add_sync_parser(subcommands)
    describe_commands(parser)
    return parser
