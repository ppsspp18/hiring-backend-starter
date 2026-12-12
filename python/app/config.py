import os
from dataclasses import dataclass

DEFAULT_DATABASE_URL = "postgresql://app:app@localhost:5432/orders"


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
            log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        )
