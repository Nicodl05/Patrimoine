"""Map exceptions to problem details. Submitted values are never echoed."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import Response

from foyer.api.problems import INVALID_CREDENTIALS, ProblemError, problem
from foyer.services import errors


def register(app: FastAPI) -> None:
    @app.exception_handler(ProblemError)
    def _problem(request: Request, exc: ProblemError) -> Response:
        extra = {"fields": exc.fields} if exc.fields else {}
        return problem(exc.status, exc.title, exc.headers, **extra)

    @app.exception_handler(HTTPException)
    def _http(request: Request, exc: HTTPException) -> Response:
        return problem(exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    def _validation(request: Request, exc: RequestValidationError) -> Response:
        fields = [".".join(str(part) for part in error["loc"]) for error in exc.errors()]
        return problem(422, "Requête invalide", fields=fields)

    @app.exception_handler(errors.InvalidInputError)
    def _input(request: Request, exc: errors.InvalidInputError) -> Response:
        # Same location format as request validation errors.
        return problem(422, str(exc), fields=[f"body.{exc.field}"])

    @app.exception_handler(errors.InvalidCredentialsError)
    def _credentials(request: Request, exc: errors.InvalidCredentialsError) -> Response:
        return problem(401, INVALID_CREDENTIALS)

    @app.exception_handler(errors.WrongPasswordError)
    def _wrong_password(request: Request, exc: errors.WrongPasswordError) -> Response:
        # 403, not 401: the session stays valid.
        return problem(403, "Mot de passe actuel incorrect")

    @app.exception_handler(errors.ThrottledError)
    def _throttled(request: Request, exc: errors.ThrottledError) -> Response:
        return problem(429, "Trop de tentatives", {"Retry-After": str(exc.retry_after)})

    @app.exception_handler(errors.NotFoundError)
    def _not_found(request: Request, exc: errors.NotFoundError) -> Response:
        return problem(404)

    @app.exception_handler(errors.ConflictError)
    def _conflict(request: Request, exc: errors.ConflictError) -> Response:
        return problem(409, str(exc))
