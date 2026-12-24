"""Login identifier normalisation."""

import unicodedata


def name_key(name: str) -> str:
    """NFKC + casefold form of a member name, used as login identifier."""
    return unicodedata.normalize("NFKC", unicodedata.normalize("NFKC", name).casefold()).strip()
