from __future__ import annotations

import os
import stat
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG = Path(os.environ.get("LABCHECK_CONFIG") or Path.home() / ".config/labcheck/config.toml")
STATE = Path(os.environ.get("LABCHECK_STATE") or Path.home() / ".local/state/labcheck")

TEMPLATE = """\
# Конфиг labcheck. Права файла должны быть 600 (chmod 600 {path}).
url = "https://labs.example.com"

# Service token Cloudflare Access (Zero Trust → Access → Service Auth → labcheck-cli)
client_id = ""
client_secret = ""
"""


@dataclass
class Config:
    url: str
    client_id: str
    client_secret: str
    path: Path

    @property
    def has_token(self) -> bool:
        return bool(self.client_id and self.client_secret)


def load() -> Config:
    data: dict = {}
    if CONFIG.exists():
        mode = stat.S_IMODE(CONFIG.stat().st_mode)
        if mode & 0o077:
            print(f"⚠ {CONFIG}: права {mode:o}, нужно 600 (chmod 600 {CONFIG})", file=sys.stderr)
        with open(CONFIG, "rb") as f:
            data = tomllib.load(f)
    return Config(
        url=str(os.environ.get("LABCHECK_URL") or data.get("url") or "https://labs.example.com").rstrip("/"),
        client_id=str(os.environ.get("LABCHECK_CLIENT_ID") or data.get("client_id") or ""),
        client_secret=str(os.environ.get("LABCHECK_CLIENT_SECRET") or data.get("client_secret") or ""),
        path=CONFIG,
    )


def init() -> Path:
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(TEMPLATE.format(path=CONFIG))
    return CONFIG
