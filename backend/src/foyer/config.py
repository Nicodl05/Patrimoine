"""Runtime configuration, read from environment variables."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

# Host names (without port) accepted in the Host header.
ALLOWED_HOSTS = frozenset({"localhost", "127.0.0.1"})


@dataclass(frozen=True)
class Settings:
    """Application settings."""

    data_dir: Path
    static_dir: Path | None
    demo: bool = False
    # Automatic backups: both are needed, neither is used in demo mode.
    backup_dir: Path | None = None
    backup_passphrase_file: Path | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        """Build settings from the process environment."""
        env = os.environ if env is None else env
        static = env.get("FOYER_STATIC_DIR")
        demo = env.get("FOYER_DEMO", "")
        if demo not in ("", "0", "1"):
            raise ValueError("FOYER_DEMO must be 0 or 1")
        backup_dir = env.get("FOYER_BACKUP_DIR")
        passphrase_file = env.get("FOYER_BACKUP_PASSPHRASE_FILE")
        return cls(
            demo=demo == "1",
            data_dir=Path(env.get("FOYER_DATA_DIR") or "~/.local/share/foyer").expanduser(),
            static_dir=Path(static) if static else None,
            backup_dir=Path(backup_dir).expanduser() if backup_dir else None,
            backup_passphrase_file=(
                Path(passphrase_file).expanduser() if passphrase_file else None
            ),
        )

    @property
    def database_path(self) -> Path:
        # Demo mode has its own file: the real database is never opened.
        return self.data_dir / ("foyer-demo.db" if self.demo else "foyer.db")
