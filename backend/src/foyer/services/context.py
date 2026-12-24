"""Objects shared by services and routes."""

from dataclasses import dataclass

from foyer.clock import Clock
from foyer.config import Settings
from foyer.db.engine import SessionMaker


@dataclass(frozen=True)
class AppContext:
    settings: Settings
    db: SessionMaker
    clock: Clock
