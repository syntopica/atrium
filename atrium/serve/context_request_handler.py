"""Read one JSON request line from the socket and write one JSON reply line."""

import json
import socketserver
import sys
from typing import Any

from atrium.serve.serve_context_request import serve_context_request
from atrium.telemetry.context_journal import ContextJournal


class ContextRequestHandler(socketserver.StreamRequestHandler):
    """One request per connection; the server object carries the shared state."""

    def handle(self) -> None:
        """Answer, or reply with the error rather than dropping the connection."""
        journal = None
        try:
            request = json.loads(self.rfile.readline())
            # A ContextServer; typed loosely because the server imports this
            # handler, so naming the class here would be an import cycle.
            server: Any = self.server
            if not isinstance(request, dict):
                raise ValueError("expected an object")
            journal = ContextJournal(request, server.state, server.index)
            reply = serve_context_request(
                request,
                server.index,
                server.holder,
                server.embedder,
                server.reranker,
                retirement_cache=server.retirements,
            )
        except (ValueError, KeyError, TypeError) as error:
            reply = {"error": f"bad_request: {error}"}
        except Exception as error:
            print(
                f"atrium serve-context: request failed: {type(error).__name__}",
                file=sys.stderr,
                flush=True,
            )
            reply = {"error": "service_failure"}
        outcome = "error" if "error" in reply else "replied"
        try:
            self.wfile.write(
                json.dumps(reply, ensure_ascii=False, allow_nan=False).encode() + b"\n"
            )
        except OSError:
            outcome = "reply_dropped"
        finally:
            if journal is not None:
                journal.end(reply, outcome)
