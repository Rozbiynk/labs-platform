"""Загрузка лаб (метаданные + модули проверок) и прогон проверок."""
from __future__ import annotations

import importlib.util
import json
import os
import socket
import traceback
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .checklib import Ctx

PKG_LABS = Path(__file__).resolve().parent / "_labs"


def labs_dir() -> Path:
    return Path(os.environ.get("LABCHECK_LABS_DIR") or PKG_LABS)


def load_labs(base: Path | None = None) -> list[dict]:
    base = base or labs_dir()
    f = base / "labs.json"
    if not f.exists():
        raise SystemExit(f"нет {f}: пакет собран без лаб (переустанови: pipx install --force ./cli)")
    labs = json.loads(f.read_text(encoding="utf-8"))
    for lab in labs:
        lab["_checks_file"] = str(base / "checks" / lab["week_dir"] / f"{lab['module']}.py")
    return labs


def find_lab(labs: list[dict], lab_id: str) -> dict | None:
    return next((l for l in labs if l["id"] == lab_id), None)


def load_module(path: str):
    spec = importlib.util.spec_from_file_location(f"labcheck_checks_{Path(path).stem}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@dataclass
class CheckResult:
    id: str
    title: str
    ok: bool
    points: int
    max_points: int
    message: str

    def api(self) -> dict:
        return {"id": self.id, "ok": self.ok, "points": self.points, "message": self.message}


def _normalize(ret, max_points: int) -> tuple[bool, str, int]:
    if not isinstance(ret, tuple) or len(ret) not in (2, 3):
        raise TypeError("проверка должна вернуть (ok, message) или (ok, message, points)")
    ok, msg = bool(ret[0]), str(ret[1] or "")
    pts = max_points if ok else 0
    if len(ret) == 3:
        pts = max(0, min(max_points, int(ret[2])))
        ok = pts == max_points
    return ok, msg, pts


def run_lab(lab: dict, ctx: Ctx | None = None, module=None) -> dict:
    ctx = ctx or Ctx.for_lab(lab)
    module = module or load_module(lab["_checks_file"])
    results: list[CheckResult] = []
    for c in lab["checks"]:
        fn = getattr(module, c["id"], None)
        try:
            if fn is None:
                raise LookupError(f"в {lab['module']}.py нет функции {c['id']}")
            ok, msg, pts = _normalize(fn(ctx), c["points"])
        except Exception as e:  # проверка не должна ронять весь прогон
            ok, pts = False, 0
            msg = f"ошибка самой проверки: {type(e).__name__}: {e}"
            if os.environ.get("LABCHECK_DEBUG"):
                traceback.print_exc()
        if not ok:
            msg = f"{c['hint']}. {msg}".strip() if msg else c["hint"]
        results.append(CheckResult(c["id"], c["title"], ok, pts, c["points"], msg[:2000] if not ok else msg[:500]))
    score = sum(r.points for r in results)
    need = -(-lab["max_points"] * lab["pass_percent"] // 100)
    return {
        "lab_id": lab["id"],
        "score": score,
        "max_score": lab["max_points"],
        "passed": score >= need,
        "checks": [r.api() for r in results],
        "client_version": __version__,
        "hostname": socket.gethostname()[:64],
        "_results": results,
        "_need": need,
    }


def api_payload(res: dict) -> dict:
    return {k: v for k, v in res.items() if not k.startswith("_")}
