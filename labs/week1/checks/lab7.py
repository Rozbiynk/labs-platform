"""Лаба 1.7. systemd-таймер lab-uptime.timer + итоговая самопроверка."""
import re

from labcheck.checklib import (check_answers, dangerous, exec_targets, owner_exec, parse_unit, unit_value,
                               verify_unit)

SERVICE = "/etc/systemd/system/lab-uptime.service"
TIMER = "/etc/systemd/system/lab-uptime.timer"
LINE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2} up\b")
HOURLY = {"hourly", "*-*-* *:00:00", "*:00:00", "*:0:0", "*-*-* *:0:0", "*:00", "*:0"}


def script(ctx):
    p = ctx.path("uptime-log.sh")
    text = ctx.read(p)
    if text is None:
        return False, "нет файла uptime-log.sh"
    problems = []
    if not owner_exec(p):
        problems.append("нет права на исполнение (chmod +x)")
    miss = [w for w in ("uptime", "date", ">>") if w not in text]
    if miss:
        problems.append("в скрипте нет: " + ", ".join(miss))
    bad = dangerous(text)
    if bad:
        problems.append("лишние опасные команды: " + ", ".join(bad))
    return (False, "; ".join(problems)) if problems else (True, "скрипт на месте")


def service(ctx):
    path = ctx.sys(SERVICE)
    text = ctx.read(path)
    if text is None:
        return False, f"нет файла {SERVICE}", 0
    u = parse_unit(text)
    pts, problems = 0, []
    if unit_value(u, "Service", "Type") == "oneshot":
        pts += 4
    else:
        problems.append("нужен Type=oneshot")
    script_path = str(ctx.path("uptime-log.sh"))
    if script_path in exec_targets(unit_value(u, "Service", "ExecStart")):
        pts += 5
    else:
        problems.append(f"ExecStart должен запускать {script_path} (абсолютный путь)")
    usr = unit_value(u, "Service", "User")
    if usr == ctx.user:
        pts += 3
    else:
        problems.append(f"User={usr or '(нет)'}, нужно User={ctx.user}")
    if unit_value(u, "Service", "Restart") in (None, "no"):
        pts += 1
    else:
        problems.append("для oneshot Restart= не нужен")
    ok, msg = verify_unit(ctx, path)
    if ok is not False:
        pts += 2
    else:
        problems.append(f"systemd-analyze verify: {msg}")
    return pts == 15, "; ".join(problems), pts


def timer_unit(ctx):
    path = ctx.sys(TIMER)
    text = ctx.read(path)
    if text is None:
        return False, f"нет файла {TIMER}", 0
    u = parse_unit(text)
    pts, problems = 0, []
    cal = unit_value(u, "Timer", "OnCalendar")
    if cal and " ".join(cal.split()) in HOURLY:
        pts += 6
    else:
        problems.append(f"OnCalendar={cal or '(нет)'}, нужно hourly")
    if (unit_value(u, "Timer", "Persistent") or "").lower() in ("true", "yes", "1", "on"):
        pts += 4
    else:
        problems.append("нужно Persistent=true")
    if "timers.target" in " ".join(u.get("Install", {}).get("WantedBy", [])).split():
        pts += 3
    else:
        problems.append("нет [Install] WantedBy=timers.target")
    ok, msg = verify_unit(ctx, path)
    if ok is not False:
        pts += 2
    else:
        problems.append(f"systemd-analyze verify: {msg}")
    return pts == 15, "; ".join(problems), pts


def timer_active(ctx):
    en = ctx.run(["systemctl", "is-enabled", "lab-uptime.timer"])
    if en.missing:
        return False, "systemctl не найден", 0
    ac = ctx.run(["systemctl", "is-active", "lab-uptime.timer"])
    pts, problems = 0, []
    if en.out.strip() == "enabled":
        pts += 5
    else:
        problems.append(f"is-enabled: {en.out.strip() or 'unknown'}")
    if ac.out.strip() == "active":
        pts += 5
    else:
        problems.append(f"is-active: {ac.out.strip() or 'unknown'}")
    return pts == 10, "; ".join(problems), pts


def log(ctx):
    lines = ctx.lines("uptime.log")
    if lines is None:
        return False, "нет файла uptime.log"
    lines = [l for l in lines if l.strip()]
    if len(lines) < 2:
        return False, f"строк {len(lines)}, нужно минимум 2 (запусти сервис вручную ещё раз)"
    bad = [l for l in lines if not LINE.match(l.strip())]
    if bad:
        return False, f"строка «{bad[0][:50]}» не вида «2026-10-27T12:00:00+03:00 up …» (date -Is)"
    return True, f"{len(lines)} записей"


def timers_txt(ctx):
    text = ctx.read("timers.txt")
    if text is None:
        return False, "нет файла timers.txt"
    return ("lab-uptime.timer" in text), ("" if "lab-uptime.timer" in text else "в timers.txt нет lab-uptime.timer")


def answers(ctx):
    return check_answers(ctx, [
        (1, 10, [["750"], ["владел", "user"], ["групп"], ["чита", "r-x", "читать и исполн", "x"]]),
        (2, 10, [["состоян", "статус", "сейчас"], ["журнал", "лог", "истори"]]),
        (3, 10, [["перезагрузк", "загрузк", "автозапуск"], ["always", "enable", "включ", "постоянно"]]),
    ])
