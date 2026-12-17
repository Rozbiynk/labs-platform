import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_path: Path
    labs_json: Path
    site_dir: Path
    team_domain: str
    aud: str
    auth_disabled: bool

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            db_path=Path(os.environ.get("DB_PATH", "/data/labs.db")),
            labs_json=Path(os.environ.get("LABS_JSON", "/app/labs.json")),
            site_dir=Path(os.environ.get("SITE_DIR", "/app/site")),
            team_domain=os.environ.get("CF_TEAM_DOMAIN", "").strip().removeprefix("https://").rstrip("/"),
            aud=os.environ.get("CF_ACCESS_AUD", "").strip(),
            auth_disabled=os.environ.get("AUTH_DISABLED") == "1",
        )
