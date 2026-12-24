"""Request dependencies: context, sessions, CSRF."""

from typing import Annotated

from fastapi import Depends, Request, Response

from foyer.api.middleware import UNSAFE_METHODS
from foyer.api.problems import ProblemError
from foyer.auth import sessions, tokens
from foyer.services import auth
from foyer.services.context import AppContext

CSRF_HEADER = "X-CSRF-Token"
# No Secure flag: the app is only served over http on the loopback interface.
SESSION_COOKIE = "foyer_session"


def get_context(request: Request) -> AppContext:
    context: AppContext = request.app.state.context
    return context


Context = Annotated[AppContext, Depends(get_context)]


def require_session(request: Request, ctx: Context) -> auth.Principal:
    """A live session. Enforces CSRF on unsafe methods."""
    token = request.cookies.get(SESSION_COOKIE)
    principal = auth.authenticate(ctx, token) if token else None
    if principal is None:
        raise ProblemError(401, "Authentification requise")
    if request.method in UNSAFE_METHODS and not tokens.csrf_matches(
        principal.token, request.headers.get(CSRF_HEADER, "")
    ):
        raise ProblemError(403, "Jeton CSRF invalide")
    return principal


CurrentSession = Annotated[auth.Principal, Depends(require_session)]


def device_label(request: Request, provided: str | None = None) -> str:
    raw = provided or request.headers.get("user-agent") or ""
    cleaned = "".join(char for char in raw if char.isprintable()).strip()
    return cleaned[:100] or "Appareil inconnu"


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(sessions.ABSOLUTE_LIFETIME.total_seconds()),
        path="/",
        httponly=True,
        samesite="strict",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="strict")
