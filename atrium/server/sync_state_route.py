"""The `GET /sync/state` address."""

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


def sync_state_route(server_id: str) -> Route:
    """Answer which server this is and whether the calling key is the source key."""

    async def state(request: Request) -> JSONResponse:
        return JSONResponse({"server_id": server_id, "source": request.scope["atrium.key"].source})

    return Route("/sync/state", state, methods=["GET"])
