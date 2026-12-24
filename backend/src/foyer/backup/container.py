"""Encrypted file format: a clear header, then AES-256-GCM of the plaintext.

Header: magic (8), version, kdf id, log2(N), r, p (1 byte each), salt (16), nonce (12).
The whole header is the associated data, so any change to it fails authentication.
"""

import secrets
import struct

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from foyer.backup.errors import BackupError

MAGIC = b"FOYERBK\x00"
VERSION = 1
KDF_SCRYPT = 1
LOG2_N = 17
# Cost accepted when reading: never weaker than what is written, and bounded because
# memory use is 128 * r * N (1 GiB at 20).
MIN_LOG2_N = 17
MAX_LOG2_N = 20
R = 8
P = 1
SALT_BYTES = 16
NONCE_BYTES = 12
TAG_BYTES = 16

_HEADER = struct.Struct(f">8sBBBBB{SALT_BYTES}s{NONCE_BYTES}s")
HEADER_BYTES = _HEADER.size


def _derive(passphrase: str, salt: bytes, log2_n: int) -> bytes:
    return Scrypt(salt=salt, length=32, n=1 << log2_n, r=R, p=P).derive(passphrase.encode())


def encrypt(plaintext: bytes, passphrase: str) -> bytes:
    """Return header, ciphertext and tag."""
    salt = secrets.token_bytes(SALT_BYTES)
    nonce = secrets.token_bytes(NONCE_BYTES)
    header = _HEADER.pack(MAGIC, VERSION, KDF_SCRYPT, LOG2_N, R, P, salt, nonce)
    key = _derive(passphrase, salt, LOG2_N)
    return header + AESGCM(key).encrypt(nonce, plaintext, header)


def decrypt(blob: bytes, passphrase: str) -> bytes:
    """Check the header, authenticate and decrypt.

    Raises:
        BackupError: not a backup, unsupported parameters, wrong passphrase or damage.
    """
    if len(blob) < HEADER_BYTES + TAG_BYTES or not blob.startswith(MAGIC):
        raise BackupError("not a Foyer backup, or truncated")
    header = blob[:HEADER_BYTES]
    _, version, kdf, log2_n, r, p, salt, nonce = _HEADER.unpack(header)
    if version != VERSION or kdf != KDF_SCRYPT:
        raise BackupError("unsupported backup format")
    if not (MIN_LOG2_N <= log2_n <= MAX_LOG2_N and r == R and p == P):
        raise BackupError("unacceptable key derivation parameters")
    try:
        return AESGCM(_derive(passphrase, salt, log2_n)).decrypt(nonce, blob[HEADER_BYTES:], header)
    except InvalidTag:
        raise BackupError("wrong passphrase, or the backup is damaged") from None
