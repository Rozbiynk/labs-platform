#!/usr/bin/env python3
"""Эталонные папки лабы 1.1: full (100/100), partial (частично), empty.

    python tests/fixtures/make_lab1.py OUT_DIR
"""
import sys
from pathlib import Path

ANSWERS = """## 1
Файлы, имя которых начинается с точки, считаются скрытыми, и ls их не показывает; флаг -a показывает всё.
Дома скрыты .bashrc, .config, .ssh и другие настройки.
## 2
Абсолютный путь отсчитывается от корня / и не зависит от текущей папки, а относительный считается от текущей.
cd .. ведёт на уровень выше, cd ~ домой, cd - в прошлую папку.
## 3
Логи обычно лежат в /var/log и в журнале systemd, а /etc хранит конфигурационные файлы системы.
"""


def full(d: Path) -> None:
    for sub in ("docs", "logs", "scripts"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    (d / "docs/notes.txt").write_text("первая\nвторая\nтретья\n")
    (d / "docs/notes.bak").write_text("первая\nвторая\nтретья\n")
    (d / "docs/todo.txt").write_text("")
    (d / "docs/README.md").write_text("")
    (d / "scripts/hello.sh").write_text("")
    log = [f"line {i} {'ERROR' if i < 3 else 'INFO'} something" for i in range(10)]
    (d / "logs/app.log").write_text("\n".join(log[:5]) + "\n\n" + "\n".join(log[5:]) + "\n")
    (d / ".secret").write_text("devops\n")
    (d / "found.txt").write_text(f"{d}/docs/todo.txt\n{d}/docs/notes.txt\n{d}/found.txt\n")
    (d / "answers.md").write_text(ANSWERS)


def partial(d: Path) -> None:
    full(d)
    (d / "docs/README.md").rename(d / "docs/readme.md")       # не переименовано
    (d / "docs/notes.bak").write_text("другое\n")            # копия не совпадает
    (d / "found.txt").write_text("./docs/todo.txt\n./docs/notes.txt\n")  # относительные пути
    (d / "answers.md").write_text(ANSWERS.split("## 3")[0])  # нет третьего ответа


def make(out: Path) -> dict[str, Path]:
    dirs = {name: out / name / "lab1" for name in ("full", "partial", "empty")}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    full(dirs["full"])
    partial(dirs["partial"])
    return dirs


if __name__ == "__main__":
    for name, d in make(Path(sys.argv[1] if len(sys.argv) > 1 else "tests/fixtures/out")).items():
        print(name, d)
