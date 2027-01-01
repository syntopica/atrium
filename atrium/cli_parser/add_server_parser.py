"""Register the `server` subcommand on the atrium parser."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_server_parser(subcommands: SubParsers) -> None:
    """Register `server`, its actions and their flags."""
    server = subcommands.add_parser("server", help="Run the self-hosted memory server")
    actions = server.add_subparsers(dest="action", required=True)
    init = actions.add_parser(
        "init", help="Create the server folder and print its source key, once"
    )
    init.add_argument("--url", required=True, help="Address the clients use")
    init.add_argument("--port", type=int, help="Listen on this port")
    init.add_argument("--socket", help="Listen on this Unix socket")
    init.add_argument(
        "--threads", type=int, default=4, help="Server thread count (default: %(default)s)"
    )
    init.add_argument("--words-only", action="store_true", help="Load no models")
    check = actions.add_parser("check", help="Report host capacity and sync receipts")
    check.add_argument(
        "--json", action="store_true", help="Print the capacity and receipt report as JSON"
    )
    start = actions.add_parser("start", help="Serve the folder until stopped")
    rebuild = actions.add_parser(
        "rebuild", help="Build the index again from the folder; a running server keeps answering"
    )
    key = actions.add_parser("key", help="Add, list and revoke access keys")
    key_actions = key.add_subparsers(dest="key_action", required=True)
    add = key_actions.add_parser("add", help="Create a key and print it, once")
    add.add_argument("name", help="Key name, never the secret value")
    add.add_argument(
        "--allow",
        action="append",
        required=True,
        help="read, remember, feedback or sync; repeatable",
    )
    add.add_argument("--source", action="store_true", help="The computer whose memory is sent")
    listing = key_actions.add_parser("list", help="Active keys and their last use")
    revoke = key_actions.add_parser("revoke", help="Withdraw a key")
    revoke.add_argument("name", help="Key name, never the secret value")
    for leaf in (init, check, start, rebuild, add, listing, revoke):
        leaf.add_argument(
            "--data",
            type=Path,
            default=Path.home() / ".atrium-server",
            help="Server data directory (default: ~/.atrium-server)",
        )
