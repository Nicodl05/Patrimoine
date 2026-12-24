"""Password policy and Argon2id hashing."""

import hashlib
import secrets
import threading
import unicodedata
from functools import cache
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from foyer.auth.names import name_key

MIN_LENGTH = 12
MAX_LENGTH = 256
# Published with the demo mode: never acceptable on real data.
PUBLIC_DEMO_PASSWORDS = ("demo-foyer-lapin-bleu", "demo-foyer-tortue-verte")

# SecLists, Passwords/Common-Credentials/100k-most-used-passwords-NCSC.txt (MIT),
# commit d3d6b5508b08e469e2e59560e6251b9f0fbf10f3.
COMMON_LIST = Path(__file__).parent / "wordlists" / "common-passwords.txt"
COMMON_LIST_SHA256 = "c2e5696882c603b76bb67a47ee970897e5a76fc4c3f5547abe3d0ca340c576e0"

_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, salt_len=16)
# Each hash costs 64 MiB: bound concurrency.
_SLOTS = threading.BoundedSemaphore(2)


class PasswordPolicyError(Exception):
    """The password is not acceptable. The French message never contains the password."""


def normalize(password: str) -> str:
    return unicodedata.normalize("NFKC", password)


@cache
def common_passwords() -> frozenset[str]:
    """Load the bundled list after checking its integrity."""
    data = COMMON_LIST.read_bytes()
    if hashlib.sha256(data).hexdigest() != COMMON_LIST_SHA256:
        raise RuntimeError("common password list failed its integrity check")
    lines = data.decode("utf-8", errors="replace").splitlines()
    return frozenset(normalize(line).casefold() for line in lines if line)


def check_policy(password: str, member_name: str, *, allow_public: bool = False) -> str:
    """Validate a new password and return its normalised form."""
    value = normalize(password)
    if not MIN_LENGTH <= len(value) <= MAX_LENGTH:
        raise PasswordPolicyError(
            f"Le mot de passe doit contenir entre {MIN_LENGTH} et {MAX_LENGTH} caractères"
        )
    folded = value.casefold()
    name = name_key(member_name)
    if folded == name or (len(name) >= 3 and name in folded):
        raise PasswordPolicyError("Le mot de passe ne doit pas contenir le prénom")
    if len(set(value)) == 1:
        raise PasswordPolicyError("Le mot de passe ne doit pas être un seul caractère répété")
    if value in PUBLIC_DEMO_PASSWORDS and not allow_public:
        raise PasswordPolicyError("Ce mot de passe est public (mode démonstration)")
    if folded in common_passwords():
        raise PasswordPolicyError("Ce mot de passe est trop courant")
    return value


def hash_password(password: str) -> str:
    with _SLOTS:
        return _HASHER.hash(normalize(password))


@cache
def _dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe(32))


def verify_password(stored_hash: str | None, password: str) -> bool:
    """Verify a password. With no hash (unknown account), spend the same work and fail."""
    target = stored_hash if stored_hash is not None else _dummy_hash()
    value = normalize(password)
    if len(value) > MAX_LENGTH:
        return False
    with _SLOTS:
        try:
            _HASHER.verify(target, value)
        except (VerificationError, InvalidHashError):
            return False
    return stored_hash is not None


def warm_up() -> None:
    """Load the list and build the dummy hash, so that no first request stands out."""
    common_passwords()
    _dummy_hash()


def needs_rehash(stored_hash: str) -> bool:
    return _HASHER.check_needs_rehash(stored_hash)
