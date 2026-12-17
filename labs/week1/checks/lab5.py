"""Лаба 1.5. systemd: свой сервис lab-clock.service."""
import re
import time

from labcheck.checklib import (check_answers, exec_targets, owner_exec, parse_unit, unit_value,
                               verify_unit)

UNIT = "lab-clock.service"
UNIT_PATH = "/etc/systemd/system/lab-clock.service"
TICK = re.compile(r"^tick \d{2}:\d{2}:\d{2}$")
FRESH = 30


def script(ctx):
    p = ctx.path("clock.sh")
    text = ctx.read(p)
    if text is None:
        return False, "нет файла clock.sh"
    problems = []
    if not owner_exec(p):
        problems.append("нет права на исполнение (chmod +x)")
    miss = [w for w in ("while", "sleep", "date", "tick") if w not in text]
    if miss:
        problems.append("в скрипте нет: " + ", ".join(miss))
    return (False, "; ".join(problems)) if problems else (True, "скрипт на месте")


def unit_valid(ctx):
    path = ctx.sys(UNIT_PATH)
    text = ctx.read(path)
    if text is None:
        return False, f"нет файла {UNIT_PATH}", 0
    u = parse_unit(text)
    pts, problems = 0, []
    script_path = str(ctx.path("clock.sh"))
    targets = exec_targets(unit_value(u, "Service", "ExecStart"))
    if script_path in targets:
        pts += 5
    elif any(t.endswith("clock.sh") and not t.startswith("/") for t in targets):
        problems.append("ExecStart: нужен абсолютный путь к clock.sh")
    else:
        problems.append(f"ExecStart должен запускать {script_path}")
    usr = unit_value(u, "Service", "User")
    if usr == ctx.user:
        pts += 3
    else:
        problems.append(f"User={usr or '(нет)'}, нужно User={ctx.user}")
    if unit_value(u, "Service", "Restart") in ("on-failure", "always"):
        pts += 3
    else:
        problems.append("Restart= должен быть on-failure или always")
    if "multi-user.target" in " ".join(u.get("Install", {}).get("WantedBy", [])).split():
        pts += 2
    else:
        problems.append("нет [Install] WantedBy=multi-user.target")
    ok, msg = verify_unit(ctx, path)
    if ok is not False:
        pts += 2
    else:
        problems.append(f"systemd-analyze verify: {msg}")
    return pts == 15, "; ".join(problems), pts


def _systemctl(ctx, *args):
    p = ctx.run(["systemctl", *args])
    if p.missing:
        return None
    return p.out.strip()


def enabled(ctx):
    v = _systemctl(ctx, "is-enabled", UNIT)
    if v is None:
        return False, "systemctl не найден"
    return (True, "enabled") if v == "enabled" else (False, f"сейчас: {v or 'unknown'}")


def active(ctx):
    v = _systemctl(ctx, "is-active", UNIT)
    if v is None:
        return False, "systemctl не найден"
    return (True, "active") if v == "active" else (False, f"сейчас: {v or 'unknown'} (systemctl status lab-clock)")


def logfile(ctx):
    p = ctx.path("clock.log")
    lines = ctx.lines(p)
    if lines is None:
        return False, "нет файла clock.log"
    age = time.time() - p.stat().st_mtime
    problems = []
    if age > FRESH:
        problems.append(f"файл не менялся {int(age)} с (сервис работает?)")
    lines = [l for l in lines if l.strip()]
    if len(lines) < 3:
        problems.append(f"строк {len(lines)}, нужно минимум 3")
    bad = [l for l in lines if not TICK.match(l.strip())]
    if bad:
        problems.append(f"строка «{bad[0][:40]}» не вида «tick ЧЧ:ММ:СС»")
    return (False, "; ".join(problems)) if problems else (True, f"{len(lines)} строк, свежий")


def restart(ctx):
    v = _systemctl(ctx, "show", UNIT, "-p", "NRestarts", "--value")
    if v is None:
        return False, "systemctl не найден"
    if not v.isdigit():
        return False, "systemd не сообщает NRestarts: обнови систему (sudo pacman -Syu)"
    if int(v) < 1:
        return False, "перезапусков 0: убей MainPID через sudo kill -9 и подожди пару секунд"
    return True, f"перезапусков: {v}"


def journal(ctx):
    text = ctx.read("journal.txt")
    if text is None:
        return False, "нет файла journal.txt"
    n = sum("tick" in l for l in text.splitlines())
    if n >= 3:
        return True, f"строк с tick: {n}"
    if not text.strip() or "No journal files" in text or "Hint: You are currently not seeing" in text:
        return False, "журнал пуст: добавь себя в группу systemd-journal и перелогинься"
    return False, f"строк с tick: {n}, нужно минимум 3"


def answers(ctx):
    return check_answers(ctx, [
        (1, 7, [["загрузк", "перезагрузк"], ["автозапуск", "сейчас"]]),
        (2, 7, [["перечит", "файл", "юнит"], ["измен", "правк"]]),
        (3, 6, [["состоян", "статус"], ["журнал", "истори", "полн"]]),
    ])
