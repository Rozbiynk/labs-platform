#!/usr/bin/env python3
"""Метаданные всех лаб -> JSON (для сервера и пакета CLI).

    tools/export_labs.py OUT.json            только метаданные
    tools/export_labs.py --cli DIR           метаданные + файлы проверок в DIR (пакет labcheck)
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import labmeta  # noqa: E402


def export(labs_dir: Path) -> list[dict]:
    return [labmeta.public_meta(l["meta"]) for l in labmeta.load_all(labs_dir)]


def write_json(path: Path, labs: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(labs, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def export_cli(labs_dir: Path, out: Path, strict: bool = True) -> None:
    labs = export(labs_dir)
    if out.exists():
        shutil.rmtree(out)
    for lab in labs:
        src = labs_dir / lab["week_dir"] / "checks" / f"{lab['module']}.py"
        if not src.exists():
            if strict:
                raise SystemExit(f"нет файла проверок {src}")
            continue
        dst = out / "checks" / lab["week_dir"] / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    (out / "__init__.py").write_text("", encoding="utf-8")
    write_json(out / "labs.json", labs)


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "--cli":
        export_cli(ROOT / "labs", Path(argv[1]))
    elif len(argv) == 1:
        write_json(Path(argv[0]), export(ROOT / "labs"))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
