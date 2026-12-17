"""Разбор файлов лаб: front matter + тело. Общий для build_docs, сервера и сборки CLI."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

SPEC_HEADING = re.compile(r"^##\s+Спецификация для реализации проверок.*$", re.M)
CRITERIA_HEADING = re.compile(r"^##\s+Критерии оценки\s*$", re.M)
REQUIRED = ("id", "title", "week", "day", "max_points", "pass_percent", "workdir", "checks")


def split(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        raise ValueError("нет front matter")
    end = text.index("\n---\n", 4)
    meta = yaml.safe_load(text[4:end])
    return meta, text[end + 5:]


def validate(meta: dict, src: Path) -> None:
    missing = [k for k in REQUIRED if k not in meta]
    if missing:
        raise ValueError(f"{src}: нет полей {missing}")
    total = sum(c["points"] for c in meta["checks"])
    if total != meta["max_points"]:
        raise ValueError(f"{src}: сумма баллов {total} != max_points {meta['max_points']}")
    ids = [c["id"] for c in meta["checks"]]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{src}: повторяются id проверок")


def module_name(src: Path) -> str:
    """labs/week1/lab3-users-permissions.md -> lab3 (файл checks/lab3.py)."""
    return src.stem.split("-", 1)[0]


def load(src: Path) -> dict:
    meta, body = split(src.read_text(encoding="utf-8"))
    meta["id"] = str(meta["id"])
    validate(meta, src)
    meta["module"] = module_name(src)
    meta["source"] = src.as_posix()
    return {"meta": meta, "body": body}


def load_all(labs_dir: Path) -> list[dict]:
    labs = [load(p) for p in sorted(labs_dir.glob("week*/lab*.md"))]
    labs.sort(key=lambda l: (l["meta"]["week"], l["meta"]["day"]))
    return labs


def public_meta(meta: dict) -> dict:
    keys = ("id", "title", "week", "day", "max_points", "pass_percent", "workdir", "checks", "module")
    out = {k: meta[k] for k in keys}
    out["week_dir"] = Path(meta["source"]).parent.name
    return out


def strip_spec(body: str) -> str:
    """Убрать раздел спецификации проверок (и разделитель --- перед ним)."""
    m = SPEC_HEADING.search(body)
    if not m:
        return body
    head = body[: m.start()].rstrip()
    if head.endswith("\n---"):
        head = head[:-4].rstrip()
    return head + "\n"


def criteria_table(meta: dict) -> str:
    rows = ["| № | Проверка | Баллы |", "|---|---|---|"]
    for i, c in enumerate(meta["checks"], 1):
        rows.append(f"| {i} | {c['title']} | {c['points']} |")
    rows.append(f"| | **Итого** | **{meta['max_points']}** |")
    need = -(-meta["max_points"] * meta["pass_percent"] // 100)
    return "\n".join(rows) + f"\n\nЗачёт: **{need} и более**.\n"


def replace_criteria(body: str, meta: dict) -> str:
    """Таблицу в разделе «Критерии оценки» заменить сгенерированной из front matter."""
    m = CRITERIA_HEADING.search(body)
    if not m:
        return body
    nxt = re.compile(r"^##\s", re.M).search(body, m.end())
    end = nxt.start() if nxt else len(body)
    return body[: m.end()] + "\n\n" + criteria_table(meta) + "\n" + body[end:]
