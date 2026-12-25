"""A real server and throwaway computers for the sync tests."""

import socket
import threading
import time

import uvicorn

from atrium.commands.run_ingest_notes import run_ingest_notes
from atrium.commands.run_ingest_synthesis import run_ingest_synthesis
from atrium.server.build_app import build_app
from atrium.server.init_server import init_server
from atrium.server.server_settings import ServerSettings
from atrium.sync.connect import connect
from atrium.sync.export_sync import export_sync
from atrium.sync.run_sync_pass import run_sync_pass
from atrium.synthesize.record_path import record_path
from atrium.synthesize.write_record import write_record


class Server:
    """A real server over ``data`` on a free port, with the requests it saw."""

    def __init__(self, data, port=0, server_id="1" * 32):
        self.data = data
        self.requests = []
        listener = socket.create_server(("127.0.0.1", port))
        self.port = listener.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        settings = ServerSettings(server_id, self.url, self.port, None, words_only=True)
        self.key = init_server(data, settings)
        app = build_app(data, settings)

        async def recorded(scope, receive, send):
            if scope["type"] == "http":
                self.requests.append((scope["method"], scope["path"]))
            await app(scope, receive, send)

        self.server = uvicorn.Server(
            uvicorn.Config(recorded, log_level="critical", lifespan="on", ws="none")
        )
        self.thread = threading.Thread(target=self.server.run, args=([listener],), daemon=True)
        self.thread.start()
        deadline = time.monotonic() + 10
        while not self.server.started:
            assert time.monotonic() < deadline
            time.sleep(0.005)

    def posts(self, path):
        return self.requests.count(("POST", path))

    def stop(self):
        self.server.should_exit = True
        self.thread.join(10)


class Computer:
    """One state folder, its registry, index and note folder."""

    def __init__(self, root, monkeypatch):
        self.root = root
        self.state = root / "state"
        self.index = self.state / "index.sqlite3"
        self.notes = root / "notes"
        self.notes.mkdir(parents=True)
        self.monkeypatch = monkeypatch
        self.use()

    def use(self):
        self.monkeypatch.setenv("ATRIUM_STATE", str(self.state))

    def records(self, *records):
        self.use()
        for record in records:
            # Records are write-once; removing one first stands for a changed file.
            record_path(self.state / "synthesis", record.job_key).unlink(missing_ok=True)
            write_record(self.state / "synthesis", record.job_key, record.record)
        run_ingest_synthesis(self.index)

    def pages(self, **pages):
        self.use()
        for name, text in pages.items():
            (self.notes / f"{name}.md").write_text(text, encoding="utf-8")
        run_ingest_notes(self.index, self.notes, "brain", ())

    def connect(self, server, key=None):
        self.use()
        connect(self.state, server.url, key or server.key, {"brain": self.notes})

    def sync(self, **options):
        self.use()
        return run_sync_pass(self.state, self.index, **options)

    def export(self, target):
        self.use()
        export_sync(self.state, self.index, target)

    def saved(self):
        return (self.state / "sync" / "state.json").read_bytes()
