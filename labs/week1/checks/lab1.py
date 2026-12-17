"""Лаба 1.1. Терминал и файловая система."""
from labcheck.checklib import check_answers, nonempty

FILES = ["docs/notes.txt", "docs/todo.txt", "logs/app.log", "scripts/hello.sh"]


def _names(ctx, rel):
    try:
        return set(p.name for p in ctx.path(rel).iterdir())
    except OSError:
        return set()


def tree(ctx):
    missing = [d + "/" for d in ("docs", "logs", "scripts") if not ctx.path(d).is_dir()]
    missing += [f for f in FILES if not ctx.path(f).is_file()]
    docs = _names(ctx, "docs")
    if not ({"readme.md", "README.md"} & docs):
        missing.append("docs/readme.md (или README.md)")
    if missing:
        return False, "не хватает: " + ", ".join(missing)
    return True, "все папки и файлы на месте"


def applog(ctx):
    lines = ctx.lines("logs/app.log")
    if lines is None:
        return False, "нет файла logs/app.log"
    lines = nonempty(lines)
    errors = sum("ERROR" in l for l in lines)
    if len(lines) != 10 or errors != 3:
        return False, f"сейчас непустых строк {len(lines)} (нужно 10), со словом ERROR {errors} (нужно 3)"
    return True, "10 строк, 3 с ERROR"


def hidden(ctx):
    p = ctx.path(".secret")
    if not p.is_file():
        return False, "нет обычного файла .secret в папке lab1"
    text = ctx.read(p)
    if (text or "").strip() != "devops":
        return False, "в .secret должно быть ровно слово devops"
    return True, ".secret на месте"


def copy_move(ctx):
    names = _names(ctx, "docs")
    problems = []
    if "README.md" not in names:
        problems.append("нет docs/README.md")
    if "readme.md" in names:
        problems.append("docs/readme.md всё ещё есть (нужно переименовать через mv, а не скопировать)")
    notes = ctx.path("docs/notes.txt")
    bak = ctx.path("docs/notes.bak")
    try:
        nb, bb = notes.read_bytes(), bak.read_bytes()
        if nb != bb:
            problems.append("notes.bak отличается от notes.txt (скопируй заново командой cp)")
        if len(nonempty(nb.decode("utf-8", "replace").splitlines())) < 3:
            problems.append("в notes.txt меньше 3 непустых строк")
    except OSError:
        problems.append("нет docs/notes.txt или docs/notes.bak")
    if problems:
        return False, "; ".join(problems)
    return True, "копия и переименование верны"


def found(ctx):
    lines = ctx.lines("found.txt")
    if lines is None:
        return False, "нет файла found.txt"
    got = {l.strip() for l in lines}
    real = ctx.workdir.resolve()  # если ~ — ссылка, find мог напечатать настоящий путь
    want = [(str(ctx.path(f)), str(real / f)) for f in ("docs/notes.txt", "docs/todo.txt")]
    miss = [w[0] for w in want if not set(w) & got]
    if not miss:
        return True, "абсолютные пути найдены"
    relative = any(l and not l.startswith("/") and l.endswith(".txt") for l in got)
    if relative or any(l.startswith("~") for l in got):
        return False, "в found.txt относительные пути или ~: используй абсолютный путь (find /home/…/lab1 -name \"*.txt\")"
    return False, "не найдены строки: " + ", ".join(miss)


def answers(ctx):
    return check_answers(ctx, [
        (1, 7, [["точк", "скрыт", "hidden"]]),
        (2, 7, [["абсолют", "от корня"], ["относител", "текущ"]]),
        (3, 6, [["/var/log"]]),
    ])
