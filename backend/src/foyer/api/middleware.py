"""Pure ASGI middleware: headers, error boundary, Host check, request guard, access log."""

import logging
import traceback
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from foyer.api.problems import problem
from foyer.config import ALLOWED_HOSTS

logger = logging.getLogger("foyer.http")

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}
# Declared sizes are refused here; FastAPI's router limit covers chunked bodies.
MAX_BODY_BYTES = 16 * 1024
# A batch of up to 500 simulated operations.
BATCH_PATHS = ("/api/budget/simulate", "/api/budget/apply")
BATCH_MAX_BODY_BYTES = 512 * 1024
# The CSV imports carry a whole file.
IMPORT_PATH = "/api/budget/import"
BROKER_IMPORT_PATH = "/api/investments/import"
IMPORT_MAX_BODY_BYTES = 512 * 1024
# A restore carries a whole encrypted database, in base64.
BACKUP_PATH = "/api/backup"
RESTORE_PATH = f"{BACKUP_PATH}/restore"
RESTORE_MAX_BODY_BYTES = 32 * 1024 * 1024


def is_api_path(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


def is_uncached_path(path: str) -> bool:
    """Paths owned by the server: never cached, never answered by the SPA."""
    return is_api_path(path) or path == "/health" or path.startswith("/health/")


def split_host(value: str) -> tuple[str, int | None] | None:
    """Parse 'host' or 'host:port'; None if anything else is in there."""
    host, separator, port = value.partition(":")
    if not host or (separator and not (port.isascii() and port.isdigit() and len(port) <= 5)):
        return None
    return host.lower(), int(port) if separator else None


def origin_allowed(origin: str, host_header: str) -> bool:
    """Same-origin check: http, allowlisted name, exact host:port of the request."""
    try:
        parts = urlsplit(origin)
        port = parts.port
    except ValueError:
        return False
    host = split_host(host_header)
    if host is None or parts.hostname not in ALLOWED_HOSTS or parts.username:
        return False
    if parts.hostname != host[0]:
        return False
    return parts.scheme == "http" and (port or 80) == (host[1] or 80)


class SecurityMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        if scope["type"] != "http":
            return  # no websocket endpoint exists
        status = 500
        started = False

        async def send_with_headers(message: Message) -> None:
            nonlocal status, started
            if message["type"] == "http.response.start":
                status, started = message["status"], True
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
                if is_uncached_path(scope["path"]):
                    headers["Cache-Control"] = "no-store"
            await send(message)

        rejection = self._reject(scope)
        try:
            if rejection is not None:
                await rejection(scope, receive, send_with_headers)
            else:
                await self.app(scope, receive, send_with_headers)
        except Exception as exc:  # error boundary: messages may carry user data
            frames = "".join(traceback.format_tb(exc.__traceback__))
            logger.error("unhandled %s\n%s", type(exc).__name__, frames)
            if not started:
                await problem(500)(scope, receive, send_with_headers)
        finally:
            # Route template only: never the raw path or query string.
            route = getattr(scope.get("route"), "path", "-")
            logger.info("%s %s %s", _safe_method(scope["method"]), route, status)

    def _reject(self, scope: Scope) -> ASGIApp | None:  # noqa: PLR0911  # one per guard
        headers = Headers(scope=scope)
        hosts = headers.getlist("host")
        parsed = split_host(hosts[0]) if len(hosts) == 1 else None
        if parsed is None or parsed[0] not in ALLOWED_HOSTS:
            return problem(400, "Hôte non autorisé")
        if scope["method"] not in UNSAFE_METHODS:
            return None
        if headers.get("sec-fetch-site") == "cross-site":
            return problem(403, "Requête intersite refusée")
        origin = headers.get("origin") or headers.get("referer")
        if not origin or not origin_allowed(origin, hosts[0]):
            return problem(403, "Origine refusée")
        has_body = headers.get("content-length", "0") != "0" or "transfer-encoding" in headers
        length = headers.get("content-length", "0")
        is_import = scope["path"].startswith((f"{IMPORT_PATH}/", f"{BROKER_IMPORT_PATH}/"))
        limit = IMPORT_MAX_BODY_BYTES if is_import else MAX_BODY_BYTES
        if scope["path"] in BATCH_PATHS:
            limit = BATCH_MAX_BODY_BYTES
        if scope["path"] == RESTORE_PATH:
            limit = RESTORE_MAX_BODY_BYTES
        if not length.isdigit() or int(length) > limit:
            return problem(413)
        media_type = headers.get("content-type", "").split(";")[0].strip().lower()
        if has_body and media_type != "application/json":
            return problem(415)
        return None


def _safe_method(method: str) -> str:
    return method if method in UNSAFE_METHODS | {"GET", "HEAD", "OPTIONS"} else "OTHER"
