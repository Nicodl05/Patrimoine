"""Business errors, mapped to problem details by the API layer.

Messages are shown to the user, hence in French.
"""


class ServiceError(Exception):
    """Base class."""


class InvalidCredentialsError(ServiceError):
    """Unknown member or wrong password at login."""


class WrongPasswordError(ServiceError):
    """Wrong current password from a logged-in member; the session stays valid."""


class ThrottledError(ServiceError):
    def __init__(self, retry_after: int) -> None:
        super().__init__("throttled")
        self.retry_after = retry_after


class NotFoundError(ServiceError):
    """Missing resource, or one owned by the other member."""


class ConflictError(ServiceError):
    """The current state does not allow the operation."""


class InvalidInputError(ServiceError):
    def __init__(self, message: str, field: str) -> None:
        super().__init__(message)
        self.field = field
