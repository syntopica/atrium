"""A limit on the time a request body may take to arrive."""

import asyncio

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class BodyDeadline:
    """Answer 408 to a body that is not whole ``seconds`` after its request began.

    Only the arrival is timed: the answer may take as long as it takes.
    """

    def __init__(self, app: ASGIApp, seconds: float) -> None:
        """Time the bodies that ``app`` reads."""
        self.app = app
        self.seconds = seconds

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Watch the body of one request."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.seconds
        whole = late = False

        async def timed() -> Message:
            nonlocal whole, late
            if whole:
                return await receive()
            try:
                async with asyncio.timeout_at(deadline):
                    message = await receive()
            except TimeoutError:
                late = True
                raise
            whole = not message.get("more_body", False)
            return message

        try:
            await self.app(scope, timed, send)
        except TimeoutError:
            if not late:
                raise
            answer = JSONResponse({"error": "request timeout"}, 408, {"Connection": "close"})
            await answer(scope, receive, send)
