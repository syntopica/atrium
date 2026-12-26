"""The `/sync` addresses, through which computers send what they have."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.server.access_key import AccessKey
from atrium.server.answer_hosted import answer_hosted
from atrium.server.import_pages import import_pages
from atrium.server.import_records import import_records
from atrium.server.import_source_file import import_source_file
from atrium.server.invalid_request_error import InvalidRequestError
from atrium.server.list_pages import list_pages
from atrium.server.read_field import read_field
from atrium.server.read_providers import read_providers
from atrium.server.receipts import Receipts
from atrium.server.server_settings import ServerSettings
from atrium.server.valid_page import valid_page
from atrium.server.wanted_records import wanted_records
from atrium.store.open_store import open_store
from atrium.sync.exported_page import ExportedPage
from atrium.sync.exported_record import ExportedRecord


def sync_routes(
    data: Path, settings: ServerSettings, kick: Callable[[], None], receipts: Receipts
) -> list[Route]:
    """Return the routes over ``data``; ``kick`` asks for the background work."""
    index = data / "index.sqlite3"

    def route(
        path: str,
        method: str,
        work: Callable[[AccessKey, bytes, dict[str, str], list[str]], Response],
        *,
        source: bool = False,
    ) -> Route:
        async def endpoint(request: Request) -> Response:
            key = request.scope["atrium.key"]
            if "sync" not in key.permissions or (source and not key.source):
                return JSONResponse({"error": "forbidden"}, 403)
            body = await request.body()
            try:
                return await run_in_threadpool(
                    work,
                    key,
                    body,
                    {**request.query_params, **request.path_params},
                    request.scope["atrium.access"].setdefault("records", []),
                )
            except InvalidRequestError:
                return JSONResponse({"error": "invalid request"}, 400)
            except Exception as error:
                # The error text can quote a record or name a path of the server.
                logging.getLogger(__name__).error("%s failed: %s", path, type(error).__name__)
                return JSONResponse({"error": "server error"}, 500)

        return Route(path, endpoint, methods=[method])

    def indexed(function: Callable[..., Any], *args: Any) -> Any:
        connection = open_store(index)
        try:
            return function(data, connection, *args)
        finally:
            connection.close()

    def state(key: AccessKey, _body: bytes, _params: dict[str, str], _ids: list[str]) -> Response:
        return JSONResponse({"server_id": settings.server_id, "source": key.source})

    def have(key: AccessKey, body: bytes, _params: dict[str, str], _ids: list[str]) -> Response:
        digests = read_field(body, "digests", dict, 5000)
        return JSONResponse({"wanted": wanted_records(data, digests, key)})

    def hosted(key: AccessKey, _body: bytes, params: dict[str, str], ids: list[str]) -> Response:
        return JSONResponse(answer_hosted(data, receipts, key.key_id, params.get("after", ""), ids))

    def records(key: AccessKey, body: bytes, _params: dict[str, str], ids: list[str]) -> Response:
        if not key.source and not (
            forget_ledger_file({"ATRIUM_STATE": str(data)}).is_file()
            and erased_conversations_file(data).is_file()
        ):
            return JSONResponse({"error": "the source computer must sync first"}, 409)
        sent = []
        for item in read_field(body, "records", list, 200):
            # Unchecked values: import_records answers `invalid` for a wrong one.
            given: dict[str, Any] = (
                {name: item.get(name) for name in ("job_key", "record", "project")}
                if isinstance(item, dict)
                else {"job_key": "", "record": {}, "project": None}
            )
            sent.append(ExportedRecord(**given))
        results = indexed(import_records, sent, key, ids)
        kick()
        return JSONResponse({"results": results})

    def page_list(
        _key: AccessKey, body: bytes, _params: dict[str, str], _ids: list[str]
    ) -> Response:
        listed = read_field(body, "pages", dict)
        confirm = read_field(body, "confirm_removal", bool)
        if not all(isinstance(digest, str) for digest in listed.values()):
            raise InvalidRequestError("a digest is not text")
        result = indexed(list_pages, listed, confirm, read_providers(body))
        return JSONResponse(result, 409 if "would_remove" in result else 200)

    def pages(_key: AccessKey, body: bytes, _params: dict[str, str], _ids: list[str]) -> Response:
        sent = []
        for item in read_field(body, "pages", list):
            if isinstance(item, dict):
                names = ("provider", "role", "path", "sha256", "text")
                given: dict[str, Any] = {name: item.get(name) for name in names}
                sent.append(ExportedPage(**given))
        good = [page for page in sent if valid_page(page)]
        indexed(import_pages, good)
        kick()
        return JSONResponse({"stored": [f"{page.provider}/{page.path}" for page in good]})

    def files(_key: AccessKey, body: bytes, params: dict[str, str], _ids: list[str]) -> Response:
        if params["name"] not in ("forget", "review", "excluded", "recipes"):
            return Response(status_code=404)
        if not import_source_file(data, params["name"], body):
            return JSONResponse({"error": "the ledger histories differ"}, 409)
        kick()
        return Response(status_code=204)

    return [
        route("/sync/state", "GET", state),
        route("/sync/hosted", "GET", hosted),
        route("/sync/have", "POST", have),
        route("/sync/records", "POST", records),
        route("/sync/pages/list", "POST", page_list, source=True),
        route("/sync/pages", "POST", pages, source=True),
        route("/sync/files/{name}", "PUT", files, source=True),
    ]
