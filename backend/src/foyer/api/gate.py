"""Keep API requests away from the database while it is being replaced.

Every API request holds a shared slot. A restore upgrades its own slot to exclusive:
new requests then wait, and the swap starts once the running ones have finished.
All state lives on the event loop.
"""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress

import anyio
from starlette.types import ASGIApp, Receive, Scope, Send

from foyer.api.middleware import is_api_path

DRAIN_TIMEOUT_SECONDS = 15.0


class GateBusyError(Exception):
    """Another restore is running, or running requests did not finish in time."""


async def run_to_completion[T](
    work: Callable[[], T], *, discard: Callable[[T], None] | None = None
) -> T:
    """Run `work` in a thread and never leave it behind.

    A thread cannot be cancelled: a cancelled caller waits for it, passes its result to
    `discard`, then lets the cancellation through.
    """
    future = asyncio.get_running_loop().run_in_executor(None, work)
    try:
        await asyncio.wait([future])
    except asyncio.CancelledError:
        with anyio.CancelScope(shield=True):
            while not future.done():
                with suppress(asyncio.CancelledError):
                    await asyncio.wait([future])
        if future.exception() is None and discard is not None:
            discard(future.result())
        raise
    return future.result()


class RestoreGate:
    def __init__(self, drain_timeout: float = DRAIN_TIMEOUT_SECONDS) -> None:
        self.drain_timeout = drain_timeout
        self._changed = asyncio.Condition()
        self._active = 0
        self._restoring = False

    @asynccontextmanager
    async def shared(self) -> AsyncIterator[None]:
        async with self._changed:
            await self._changed.wait_for(lambda: not self._restoring)
            self._active += 1
        try:
            yield
        finally:
            # A cancelled request must still give its slot back.
            with anyio.CancelScope(shield=True):
                async with self._changed:
                    self._active -= 1
                    self._changed.notify_all()

    @asynccontextmanager
    async def exclusive(self) -> AsyncIterator[None]:
        """Must be entered by a request already holding a shared slot."""
        async with self._changed:
            if self._restoring:
                raise GateBusyError
            self._restoring = True
        try:
            try:
                async with asyncio.timeout(self.drain_timeout), self._changed:
                    await self._changed.wait_for(lambda: self._active == 1)
            except TimeoutError:
                raise GateBusyError from None
            yield
        finally:
            with anyio.CancelScope(shield=True):
                async with self._changed:
                    self._restoring = False
                    self._changed.notify_all()


class GateMiddleware:
    def __init__(self, app: ASGIApp, gate: RestoreGate) -> None:
        self.app = app
        self.gate = gate

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not is_api_path(scope["path"]):
            await self.app(scope, receive, send)
            return
        async with self.gate.shared():
            await self.app(scope, receive, send)
