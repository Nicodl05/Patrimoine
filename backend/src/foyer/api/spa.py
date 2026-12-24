"""Serve the built single-page app for every request no API route matched."""

from pathlib import Path

from starlette.responses import FileResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from foyer.api.middleware import is_uncached_path
from foyer.api.problems import problem


def resolve_file(static_dir: Path, path: str) -> Path | None:
    """File to serve for a URL path: the asset itself, else index.html; None for 404."""
    root = static_dir.resolve()
    relative = path.lstrip("/")
    if relative and "\x00" not in relative:
        candidate = (root / relative).resolve()
        if candidate.is_relative_to(root) and candidate.is_file():
            return candidate
    if relative == "assets" or relative.startswith("assets/"):
        return None
    index = root / "index.html"
    return index if index.is_file() else None


def spa_app(static_dir: Path | None) -> ASGIApp:
    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return
        path: str = scope["path"]
        file = None
        if not is_uncached_path(path) and static_dir is not None:
            if scope["method"] not in ("GET", "HEAD"):
                await problem(405, headers={"Allow": "GET, HEAD"})(scope, receive, send)
                return
            file = resolve_file(static_dir, path)
        response = problem(404) if file is None else FileResponse(file)
        await response(scope, receive, send)

    return app
