"""Opaque session tokens and CSRF tokens."""

import hashlib
import hmac
import secrets

_CSRF_CONTEXT = b"foyer-csrf"


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def csrf_token(session_token: str) -> str:
    """Derive the CSRF token from the session token.

    The database only holds the hash of the session token, so reading it does not
    allow forging CSRF tokens, and no server secret is needed.
    """
    return hmac.new(session_token.encode(), _CSRF_CONTEXT, hashlib.sha256).hexdigest()


def csrf_matches(session_token: str, provided: str) -> bool:
    return hmac.compare_digest(csrf_token(session_token).encode(), provided.encode())
