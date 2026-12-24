"""RFC 9457 problem details."""

from collections.abc import Mapping
from http import HTTPStatus

from starlette.responses import JSONResponse

MEDIA_TYPE = "application/problem+json"
INVALID_CREDENTIALS = "Identifiants invalides"
# Titles are shown to the user.
_TITLES = {
    404: "Introuvable",
    405: "Méthode non autorisée",
    408: "Délai d'envoi dépassé",
    413: "Requête trop volumineuse",
    415: "Format non pris en charge",
    500: "Erreur interne",
}


class ProblemError(Exception):
    def __init__(
        self,
        status: int,
        title: str | None = None,
        headers: Mapping[str, str] | None = None,
        fields: list[str] | None = None,
    ) -> None:
        super().__init__(status)
        self.status = status
        self.title = title
        self.headers = headers
        self.fields = fields


def problem(
    status: int,
    title: str | None = None,
    headers: Mapping[str, str] | None = None,
    **extra: object,
) -> JSONResponse:
    body = {
        "type": "about:blank",
        "title": title or _TITLES.get(status) or HTTPStatus(status).phrase,
        "status": status,
        **extra,
    }
    return JSONResponse(body, status_code=status, headers=headers, media_type=MEDIA_TYPE)
