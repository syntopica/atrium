"""The `server` handler of the atrium CLI."""

import json
import secrets
import sqlite3
import sys
from argparse import Namespace
from pathlib import Path

from atrium.server.add_key import add_key
from atrium.server.init_server import init_server
from atrium.server.read_keys import read_keys
from atrium.server.read_last_use import read_last_use
from atrium.server.revoke_key import revoke_key
from atrium.server.server_settings import ServerSettings


def run_server(args: Namespace) -> int:
    """Set the server folder up, serve it, rebuild its index or manage its keys."""
    try:
        if args.action == "check":
            from atrium.server.check_host import check_host

            report = check_host(args.data)
            print(
                json.dumps(report)
                if args.json
                else "\n".join(f"{key}: {value}" for key, value in report.items())
            )
            return 0
        if args.action == "init":
            settings = ServerSettings(
                server_id=secrets.token_hex(16),
                url=args.url,
                port=args.port,
                socket=str(Path(args.socket).absolute()) if args.socket else args.socket,
                threads=args.threads,
                words_only=args.words_only,
            )
            print(init_server(args.data, settings))
            return 0
        # Refuses a folder that was never set up, before anything is written in it.
        ServerSettings.read(args.data)
        if args.action == "start":
            # Imported here: only this action needs the `server` extra.
            from atrium.server.start_server import start_server

            return start_server(args.data)
        if args.action == "rebuild":
            from atrium.server.rebuild_index import rebuild_index

            damaged = rebuild_index(args.data)
            if damaged:
                print(f"rebuilt with {damaged} damaged record files set aside", file=sys.stderr)
                return 1
        elif args.key_action == "add":
            print(add_key(args.data, args.name, frozenset(args.allow), source=args.source))
        elif args.key_action == "revoke":
            revoke_key(args.data, args.name)
        else:
            for key in read_keys(args.data).values():
                permissions = ",".join(sorted(key.permissions))
                last = read_last_use(args.data, key.key_id)
                print(f"{key.name}\t{permissions}\t{key.created}\t{last}")
    except (ImportError, OSError, ValueError, TypeError, sqlite3.Error) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 1
    return 0
