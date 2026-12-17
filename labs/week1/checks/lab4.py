"""Лаба 1.4. Процессы и пакеты (pacman, yay)."""
import re

from labcheck.checklib import check_answers, dangerous, nonempty, owner_exec

SCRIPT_TIMEOUT = 5


def packages(ctx):
    p = ctx.run(["pacman", "-Qq", "htop", "tealdeer"])
    if p.missing:
        return False, "pacman не найден: лаба рассчитана на Arch-системы"
    if not p.ok:
        miss = [l.split("'")[1] for l in p.err.splitlines() if "'" in l]
        return False, "не установлены: " + (", ".join(miss) or p.err.strip()[:100])
    return True, "htop и tealdeer установлены"


def topmem(ctx):
    lines = ctx.lines("top_mem.txt")
    if lines is None:
        return False, "нет файла top_mem.txt"
    lines = nonempty(lines)
    if len(lines) != 6:
        return False, f"строк {len(lines)}, нужно 6 (шапка + 5 процессов, head -6)"
    if not lines[0].lstrip().startswith("USER"):
        return False, "первая строка должна быть шапкой ps (USER PID %CPU %MEM …)"
    try:
        mem = [float(l.split()[3].replace(",", ".")) for l in lines[1:]]
    except (IndexError, ValueError):
        return False, "в 4-м столбце (%MEM) не числа: это точно вывод ps aux?"
    if any(a < b for a, b in zip(mem, mem[1:])):
        return False, "%MEM не убывает: забыт --sort=-%mem?"
    return True, "сортировка по памяти верная"


def killed(ctx):
    text = ctx.read("sleep_pid.txt")
    if text is None:
        return False, "нет файла sleep_pid.txt"
    s = text.strip()
    if not s.isdigit() or int(s) <= 1:
        return False, f"в sleep_pid.txt должно быть одно число (PID), сейчас «{s[:30]}»"
    proc = ctx.sys(f"/proc/{s}")
    comm = ctx.read(proc / "comm")
    if proc.exists() and comm is not None and comm.strip() == "sleep":
        return False, f"процесс {s} ещё работает, останови его: kill {s}"
    return True, f"процесс {s} завершён"


def pkginfo(ctx):
    pts, problems = 0, []
    info = ctx.lines("openssh_info.txt")
    if info is None:
        problems.append("нет openssh_info.txt")
    elif any(l.startswith("Name") and "openssh" in l for l in info) and any(l.startswith("Version") for l in info):
        pts += 8
    else:
        problems.append("openssh_info.txt не похож на вывод pacman -Qi openssh")
    owner = ctx.read("owner.txt")
    if owner is None:
        problems.append("нет owner.txt")
    elif "openssh" in owner and "/usr/bin/ssh" in owner:
        pts += 7
    else:
        problems.append("owner.txt не похож на вывод pacman -Qo /usr/bin/ssh")
    return pts == 15, "; ".join(problems), pts


def script(ctx):
    p = ctx.path("proc_report.sh")
    text = ctx.read(p)
    if text is None:
        return False, "нет файла proc_report.sh", 0
    if not owner_exec(p):
        return False, "нет права на исполнение: chmod +x proc_report.sh", 0
    bad = dangerous(text)
    if bad:
        return False, f"скрипт не запущен: в нём есть {', '.join(bad)} — для отчёта это не нужно", 5
    r = ctx.run([str(p)], timeout=SCRIPT_TIMEOUT, cwd=ctx.workdir)
    if r.timed_out:
        return False, f"скрипт не завершился за {SCRIPT_TIMEOUT} с", 5
    if not r.ok:
        return False, f"скрипт завершился с кодом {r.rc}: {r.err.strip()[:150]}", 5
    out = nonempty(r.out.splitlines())
    if len(out) < 4:
        return False, f"вывод: {len(out)} непустых строк, нужно минимум 4", 5
    first = out[0].strip()
    m = re.search(r"\d+", first)
    if not m:
        return False, f"первая строка «{first[:40]}» должна содержать число процессов", 5
    num = m.group()
    if int(num) <= 10:
        return False, f"процессов {num}? Похоже на ошибку подсчёта (ps -e | wc -l)", 5
    names = [l.strip() for l in out[1:4]]
    if any(n == "COMMAND" for n in names):
        return False, "в строках 2–4 осталась шапка COMMAND (tail -n +2)", 5
    return True, f"процессов {num}, топ: {', '.join(names)}", 20


def answers(ctx):
    return check_answers(ctx, [
        (1, 7, [["sigterm", "15", "вежлив", "заверш"], ["9", "sigkill", "принудит"]]),
        (2, 7, [["aur"], ["сообщест", "пользовател", "рецепт", "pkgbuild"], ["частичн", "обновлен"]]),
        (3, 6, [["фон"], ["pid"]]),
    ])
