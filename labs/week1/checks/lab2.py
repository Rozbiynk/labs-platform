"""Лаба 1.2. Пайпы, перенаправление и поиск по тексту."""
import re
from collections import Counter

from labcheck.checklib import check_answers, nonempty

PID = re.compile(r"\[\d+\]")


def _boot(ctx):
    return ctx.lines("boot.log")


def _expected(ctx):
    boot = _boot(ctx)
    return None if boot is None else [l for l in boot if "error" in l.lower()]


def _norm(name):
    name = PID.sub("", name)
    return name[:-1] if name.endswith(":") else name


def bootlog(ctx):
    boot = _boot(ctx)
    if boot is None:
        return False, "нет файла boot.log"
    if len(boot) <= 100:
        return False, f"в boot.log {len(boot)} строк, нужно больше 100"
    return True, f"{len(boot)} строк"


def errors(ctx):
    exp = _expected(ctx)
    got = ctx.lines("errors.txt")
    if got is None:
        return False, "нет файла errors.txt"
    if exp is None:
        return False, "сначала нужен boot.log"
    if got != exp:
        return False, f"ожидалось строк {len(exp)}, найдено {len(got)}"
    return True, f"{len(got)} строк"


def count(ctx):
    text = ctx.read("count.txt")
    if text is None:
        return False, "нет файла count.txt"
    s = text.strip()
    if not s.isdigit():
        return False, f"в count.txt должно быть только число, сейчас «{s[:40]}» (сравни wc -l < файл и wc -l файл)"
    got = ctx.lines("errors.txt")
    exp = _expected(ctx)
    valid = {len(x) for x in (got, exp) if x is not None}
    if int(s) not in valid:
        return False, f"число {s} не совпадает с числом строк errors.txt ({', '.join(map(str, sorted(valid))) or '?'})"
    return True, s


def top_units(ctx):
    lines = ctx.lines("top_units.txt")
    if lines is None:
        return False, "нет файла top_units.txt"
    lines = nonempty(lines)
    if len(lines) != 5:
        return False, f"строк {len(lines)}, нужно ровно 5"
    boot = _boot(ctx)
    if boot is None:
        return False, "сначала нужен boot.log"
    freq = Counter(_norm(t[4]) for t in (l.split() for l in boot) if len(t) >= 5)
    rows = []
    for l in lines:
        m = re.match(r"^\s*(\d+)\s+(\S+)\s*$", l)
        if not m:
            return False, f"строка «{l.strip()[:60]}» не в формате «число имя»"
        rows.append((int(m.group(1)), _norm(m.group(2))))
    nums = [n for n, _ in rows]
    if any(a < b for a, b in zip(nums, nums[1:])):
        return False, "числа должны идти по убыванию (sort -rn)"
    for n, name in rows:
        if freq.get(name) != n:
            return False, f"для «{name}» в boot.log {freq.get(name, 0)} строк, а у тебя {n}"
    if freq and nums[0] != max(freq.values()):
        return False, f"первым должен быть самый частый источник ({max(freq.values())} строк)"
    return True, "топ-5 совпадает"


def report(ctx):
    lines = ctx.lines("report.txt")
    if lines is None:
        return False, "нет файла report.txt"
    lines = nonempty(lines)
    cnt = (ctx.read("count.txt") or "").strip()
    if len(lines) < 2 or lines[0].strip() != "== report ==":
        return False, "первая строка должна быть «== report ==», вторая — число"
    if lines[1].strip() != cnt:
        return False, f"вторая строка «{lines[1].strip()}», а в count.txt «{cnt}»"
    return True, "отчёт собран"


def answers(ctx):
    return check_answers(ctx, [
        (1, 7, [["дописы", "конец"], ["перезапис", "затир", "удал"]]),
        (2, 7, [["вывод", "stdout"], ["ввод", "stdin", "следующ"]]),
        (3, 6, [["соседн", "подряд", "отсортир"]]),
    ])
