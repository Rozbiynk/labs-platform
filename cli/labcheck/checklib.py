"""Контекст и хелперы для функций проверок (checks/labN.py).

Функция проверки: ``def <check_id>(ctx: Ctx)`` и возвращает
``(ok, message)`` — баллы «всё или ничего», либо ``(ok, message, points)`` — частичные.
``message`` — конкретика (что нашли, что ожидали); подсказку из front matter runner
добавит сам.

Правила (PLAN.md, раздел 6): только чтение, без sudo, внешние команды только через
``ctx.run`` (таймаут 10 с), приватные ключи и пароли не читать.
"""
from __future__ import annotations

import getpass
import os
import re
import shutil
import stat
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

TIMEOUT = 10
MAX_READ = 2 * 1024 * 1024

# Признаки опасного скрипта: такой скрипт ученика не запускаем.
DANGEROUS = ("sudo", "rm ", "kill", "mkfs", "dd ", ":(){", ">/dev/", "curl", "wget")


@dataclass
class Proc:
    rc: int
    out: str
    err: str

    @property
    def ok(self) -> bool:
        return self.rc == 0

    @property
    def missing(self) -> bool:
        return self.rc == 127

    @property
    def timed_out(self) -> bool:
        return self.rc == 124


def _real_run(args: list[str], timeout: float, cwd: Path | None) -> Proc:
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=cwd,
                           stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C", "SYSTEMD_PAGER": "",
                                                          "PAGER": "cat"})
        return Proc(p.returncode, p.stdout, p.stderr)
    except FileNotFoundError:
        return Proc(127, "", f"{args[0]}: команда не найдена")
    except PermissionError as e:
        return Proc(126, "", str(e))
    except subprocess.TimeoutExpired:
        return Proc(124, "", f"{args[0]}: превышен таймаут {timeout} с")


@dataclass
class Ctx:
    workdir: Path
    home: Path
    user: str
    uid: int
    lab: dict = field(default_factory=dict)
    root: Path = Path("/")          # подмена корня в тестах: ctx.sys("/srv/lab3") -> root/srv/lab3
    runner: Callable[[list[str], float, Path | None], Proc] = _real_run
    _cache: dict = field(default_factory=dict)

    @classmethod
    def for_lab(cls, lab: dict, **kw) -> "Ctx":
        home = Path(kw.pop("home", None) or Path.home())
        workdir = kw.pop("workdir", None) or expand(lab["workdir"], home)
        return cls(workdir=Path(workdir), home=home, user=kw.pop("user", None) or getpass.getuser(),
                   uid=kw.pop("uid", os.getuid()), lab=lab, **kw)

    # --- файлы
    def path(self, rel: str) -> Path:
        return self.workdir / rel

    def sys(self, abspath: str) -> Path:
        """Системный абсолютный путь (с учётом подменённого корня)."""
        return self.root / abspath.lstrip("/")

    def read(self, p: str | Path, limit: int = MAX_READ) -> str | None:
        """Текст файла или None (нет файла, не файл, нет прав). rel — от workdir."""
        p = p if isinstance(p, Path) else self.path(p)
        try:
            if not p.is_file():
                return None
            with open(p, "rb") as f:
                return f.read(limit).decode("utf-8", errors="replace")
        except OSError:
            return None

    def lines(self, p: str | Path) -> list[str] | None:
        t = self.read(p)
        return None if t is None else t.splitlines()

    # --- команды
    def run(self, args: list[str], timeout: float = TIMEOUT, cwd: Path | None = None) -> Proc:
        if args and args[0] == "sudo":
            raise RuntimeError("sudo в проверках запрещён")
        return self.runner(list(args), timeout, cwd)

    def which(self, name: str) -> bool:
        return shutil.which(name) is not None if self.runner is _real_run else not self.run([name, "--version"]).missing

    # --- пользователи и группы (из базы, не из текущего сеанса)
    def passwd(self, name: str) -> dict | None:
        p = self.run(["getent", "passwd", name])
        if not p.ok or not p.out.strip():
            return None
        f = p.out.strip().split("\n")[0].split(":")
        if len(f) < 7:
            return None
        return {"name": f[0], "uid": int(f[2]), "gid": int(f[3]), "home": f[5], "shell": f[6]}

    def group(self, name: str) -> dict | None:
        p = self.run(["getent", "group", name])
        if not p.ok or not p.out.strip():
            return None
        return _parse_group(p.out.strip().split("\n")[0])

    def all_groups(self) -> list[dict]:
        if "groups" not in self._cache:
            p = self.run(["getent", "group"])
            self._cache["groups"] = [g for g in map(_parse_group, p.out.splitlines()) if g] if p.ok else []
        return self._cache["groups"]

    def user_gids(self, name: str) -> set[int] | None:
        pw = self.passwd(name)
        if not pw:
            return None
        return {pw["gid"]} | {g["gid"] for g in self.all_groups() if name in g["members"]}

    def can(self, name: str, path: Path, bit: str) -> bool:
        """Может ли пользователь name получить доступ bit (r/w/x) к path (с учётом x на всех папках пути)."""
        pw = self.passwd(name)
        gids = self.user_gids(name)
        if not pw or gids is None:
            return False
        uid = pw["uid"]
        want = {"r": 4, "w": 2, "x": 1}[bit]
        rel = path.relative_to(self.root) if self.root != Path("/") else path.relative_to("/")
        chain = [self.root] + [self.root / Path(*rel.parts[: i + 1]) for i in range(len(rel.parts) - 1)]
        try:
            for d in chain:
                if not _allowed(os.stat(d), uid, gids, 1):
                    return False
            return _allowed(os.stat(path), uid, gids, want)
        except OSError:
            return False


def _parse_group(line: str) -> dict | None:
    f = line.split(":")
    if len(f) < 4 or not f[2].isdigit():
        return None
    return {"name": f[0], "gid": int(f[2]), "members": [m for m in f[3].split(",") if m]}


def _allowed(st: os.stat_result, uid: int, gids: set[int], want: int) -> bool:
    if uid == 0:
        return want != 1 or bool(st.st_mode & 0o111) or stat.S_ISDIR(st.st_mode)
    mode = st.st_mode
    if st.st_uid == uid:
        bits = (mode >> 6) & 7
    elif st.st_gid in gids:
        bits = (mode >> 3) & 7
    else:
        bits = mode & 7
    return bool(bits & want)


def expand(p: str, home: Path) -> Path:
    return home / p[2:] if p.startswith("~/") else (home if p == "~" else Path(p))


def mode(p: Path) -> int | None:
    try:
        return stat.S_IMODE(os.stat(p).st_mode)
    except OSError:
        return None


def owner_exec(p: Path) -> bool:
    m = mode(p)
    return m is not None and bool(m & 0o100)


def dangerous(text: str) -> list[str]:
    return [w for w in DANGEROUS if w in text]


def nonempty(lines: list[str]) -> list[str]:
    return [l for l in lines if l.strip()]


# --- answers.md

SECTION = re.compile(r"^##\s*(\d+)\s*$", re.M)
MIN_ANSWER = 40


def parse_answers(text: str) -> dict[str, str]:
    parts = SECTION.split(text)
    out: dict[str, str] = {}
    for i in range(1, len(parts) - 1, 2):
        out[parts[i]] = parts[i + 1].strip()
    return out


def check_answers(ctx: Ctx, spec: list[tuple[int, int, list[list[str]]]], fname: str = "answers.md"):
    """spec: [(номер, баллы, [[слова группы 1], [группа 2], ...]), ...].

    Раздел засчитывается, если он есть, длина >= 40 символов и в нём есть хотя бы одно
    слово из каждой группы (без учёта регистра).
    """
    text = ctx.read(fname)
    total = sum(s[1] for s in spec)
    if text is None:
        return False, f"нет файла {fname} в {ctx.workdir}", 0
    sections = parse_answers(text)
    pts, problems = 0, []
    for num, p, groups in spec:
        body = sections.get(str(num))
        if body is None:
            problems.append(f"нет раздела «## {num}»")
            continue
        if len(body) < MIN_ANSWER:
            problems.append(f"№{num}: слишком коротко ({len(body)} симв., нужно от {MIN_ANSWER})")
            continue
        low = body.lower()
        miss = [g for g in groups if not any(w.lower() in low for w in g)]
        if miss:
            problems.append(f"№{num}: ответ не раскрывает вопрос, перечитай теорию и ответь своими словами")
            continue
        pts += p
    return pts == total, "; ".join(problems), pts


# --- юниты systemd

def parse_unit(text: str) -> dict[str, dict[str, list[str]]]:
    """Простой разбор unit-файла: {секция: {ключ: [значения по порядку]}}."""
    out: dict[str, dict[str, list[str]]] = {}
    sec = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in "#;":
            continue
        if line.startswith("[") and line.endswith("]"):
            sec = out.setdefault(line[1:-1], {})
            continue
        if sec is None or "=" not in line:
            continue
        k, v = line.split("=", 1)
        sec.setdefault(k.strip(), []).append(v.strip())
    return out


def unit_value(unit: dict, section: str, key: str) -> str | None:
    vals = unit.get(section, {}).get(key)
    return vals[-1] if vals else None


def exec_targets(value: str | None) -> list[str]:
    """Токены ExecStart без префиксов (-@+!:), например ['/bin/bash', '/home/u/x.sh']."""
    if not value:
        return []
    return [t.lstrip("-@+!:") for t in value.split()]


def verify_unit(ctx: "Ctx", path: Path) -> tuple[bool | None, str]:
    """systemd-analyze verify: (True/False, текст) или (None, …) — утилиты нет, пункт пропускается."""
    p = ctx.run(["systemd-analyze", "verify", str(path)])
    if p.missing:
        return None, "systemd-analyze не найден, пункт verify пропущен"
    if p.timed_out:
        return None, "systemd-analyze не ответил, пункт verify пропущен"
    msg = (p.err or p.out).strip().splitlines()
    return p.ok, (msg[0][:200] if msg else "")
