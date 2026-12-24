"""Password policy, hashing and throttling primitives."""

import hashlib
import threading

import pytest
from hypothesis import given
from hypothesis import strategies as st

from foyer.auth import passwords, throttle


@pytest.mark.parametrize(
    "password",
    [
        "eleven-char",
        "x" * 257,
        "a" * 20,
        "my-name-is-Alexandre-ok",
        "ALEXANDRE-the-great-2026",
    ],
)
def test_password_policy_rejects(password: str) -> None:
    with pytest.raises(passwords.PasswordPolicyError) as caught:
        passwords.check_policy(password, "Alexandre")
    assert password not in str(caught.value)


def test_password_policy_rejects_common_passwords() -> None:
    common = passwords.common_passwords()
    assert len(common) > 50_000
    long_entry = next(p for p in sorted(common) if len(p) >= 14 and len(set(p)) > 1)
    with pytest.raises(passwords.PasswordPolicyError, match="trop courant"):
        passwords.check_policy(long_entry.upper(), "Zoe")


def test_password_is_nfkc_normalised() -> None:
    wide = "\uff50assphrase-with-width"
    assert passwords.check_policy(wide, "Zoe") == "passphrase-with-width"
    stored = passwords.hash_password(wide)
    assert passwords.verify_password(stored, "passphrase-with-width")
    assert stored.startswith("$argon2id$v=19$m=65536,t=3,p=4$")
    assert not passwords.verify_password(None, wide)
    assert not passwords.verify_password("garbage", wide)


def test_tampered_common_list_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    digest = hashlib.sha256(passwords.COMMON_LIST.read_bytes()).hexdigest()
    assert digest == passwords.COMMON_LIST_SHA256
    monkeypatch.setattr(passwords, "COMMON_LIST_SHA256", "0" * 64)
    passwords.common_passwords.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="integrity"):
            passwords.common_passwords()
    finally:
        passwords.common_passwords.cache_clear()


def test_at_most_two_concurrent_hashes(monkeypatch: pytest.MonkeyPatch) -> None:
    running, peak, lock = 0, 0, threading.Lock()
    release = threading.Event()

    class Slow:
        def hash(self, value: str) -> str:
            nonlocal running, peak
            with lock:
                running += 1
                peak = max(peak, running)
            release.wait(0.05)
            with lock:
                running -= 1
            return value

    monkeypatch.setattr(passwords, "_HASHER", Slow())
    threads = [threading.Thread(target=passwords.hash_password, args=("x",)) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert peak == 2


@given(st.integers(min_value=0, max_value=10_000))
def test_lock_duration(failures: int) -> None:
    seconds = throttle.lock_seconds(failures, 5)
    assert seconds == (0 if failures < 5 else min(2 ** (failures - 5), 900))


def test_twelve_characters_are_enough() -> None:
    assert passwords.check_policy("kite-walnut7", "Zoe") == "kite-walnut7"
