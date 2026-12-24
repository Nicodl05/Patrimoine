"""Guard the restore upload, the only large body: session first, one at a time, in time."""

import asyncio

from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from foyer.api.deps import SESSION_COOKIE
from foyer.api.middleware import RESTORE_PATH
from foyer.api.problems import problem
from foyer.services import auth

READ_TIMEOUT_SECONDS = 60.0


class UploadGuard:
    """State of the single upload slot; it lives on the event loop."""

    def __init__(self, read_timeout: float = READ_TIMEOUT_SECONDS) -> None:
        self.read_timeout = read_timeout
        self.busy = False


class RestoreUploadMiddleware:
    def __init__(self, app: ASGIApp, guard: UploadGuard) -> None:
        self.app = app
        self.guard = guard

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != RESTORE_PATH or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        # Nothing of the body is read before this. CSRF is checked by the route.
        token = Request(scope).cookies.get(SESSION_COOKIE)
        context = scope["app"].state.context
        if not token or await run_in_threadpool(auth.authenticate, context, token) is None:
            await problem(401, "Authentification requise")(scope, receive, send)
            return
        if self.guard.busy:
            title = "Une autre opération est en cours : réessayez dans un instant"
            await problem(429, title, {"Retry-After": "5"})(scope, receive, send)
            return
        self.guard.busy = True
        try:
            await self.app(scope, self._in_time(receive), send)
        finally:
            self.guard.busy = False

    def _in_time(self, receive: Receive) -> Receive:
        """Give the whole body, not each chunk, a deadline."""
        deadline = asyncio.get_running_loop().time() + self.guard.read_timeout
        complete = False

        async def timed() -> Message:
            nonlocal complete
            if complete:
                return await receive()
            try:
                async with asyncio.timeout_at(deadline):
                    message = await receive()
            except TimeoutError:
                raise HTTPException(408) from None
            complete = not message.get("more_body", False)
            return message

        return timed
