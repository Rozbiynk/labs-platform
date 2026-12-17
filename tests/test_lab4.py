import os

from labcheck.checklib import Proc

ANSWERS = """## 1
kill посылает SIGTERM (15) и вежливо просит процесс завершиться, а kill -9 шлёт SIGKILL и убивает принудительно.
## 2
AUR это рецепты PKGBUILD от сообщества, yay умеет их собирать, а pacman нет. pacman -Sy без -u даёт частичное обновление.
## 3
Знак & запускает команду в фоне, терминал остаётся свободным, а $! хранит PID последнего фонового процесса.
"""

TOP = """USER         PID %CPU %MEM    VSZ   RSS TTY      STAT START   TIME COMMAND
u          1500  3.0 12.5 999 999 ?        Sl   10:00   1:00 /usr/bin/firefox
u          1501  1.0  8.1 999 999 ?        Sl   10:00   1:00 /usr/bin/plasmashell
u          1502  0.5  4.0 999 999 ?        Sl   10:00   1:00 kwin_wayland
u          1503  0.1  4.0 999 999 ?        Sl   10:00   1:00 code
u          1504  0.0  1.2 999 999 ?        Sl   10:00   1:00 konsole
"""

SCRIPT = """#!/bin/bash
echo 237
printf 'firefox\\nplasmashell\\nkwin_wayland\\n'
"""


def solve(d, root):
    (d / "top_mem.txt").write_text(TOP)
    (d / "sleep_pid.txt").write_text("4242\n")
    (d / "openssh_info.txt").write_text("Name            : openssh\nVersion         : 10.2p1-1\n")
    (d / "owner.txt").write_text("/usr/bin/ssh is owned by openssh 10.2p1-1\n")
    (d / "proc_report.sh").write_text(SCRIPT)
    os.chmod(d / "proc_report.sh", 0o755)
    (d / "answers.md").write_text(ANSWERS)
    (root / "proc").mkdir(parents=True, exist_ok=True)


def runner(fake, installed=True):
    pac = Proc(0, "htop\ntealdeer\n", "") if installed else Proc(1, "htop\n", "error: package 'tealdeer' was not found\n")
    return fake({("pacman", "-Qq"): pac})  # остальное (скрипт ученика) — по-настоящему


def test_lab4_full(labs, tmp_path, fake, ctx_for, run_checks):
    root = tmp_path / "root"
    solve(tmp_path, root)
    total, checks = run_checks(labs["1.4"], ctx_for(labs["1.4"], workdir=tmp_path, root=root, runner=runner(fake)))
    assert total == 100, checks


def test_lab4_still_running_and_bad_script(labs, tmp_path, fake, ctx_for, run_checks):
    root = tmp_path / "root"
    solve(tmp_path, root)
    (root / "proc/4242").mkdir(parents=True)
    (root / "proc/4242/comm").write_text("sleep\n")
    (tmp_path / "proc_report.sh").write_text("#!/bin/bash\nps -e | wc -l\nkill 1\n")
    lines = TOP.splitlines()
    (tmp_path / "top_mem.txt").write_text("\n".join([lines[0], lines[5]] + lines[1:5]) + "\n")
    total, checks = run_checks(labs["1.4"], ctx_for(labs["1.4"], workdir=tmp_path, root=root,
                                                    runner=runner(fake, installed=False)))
    assert "tealdeer" in checks["packages"]["message"]
    assert "ещё работает" in checks["killed"]["message"]
    assert checks["script"]["points"] == 5 and "не запущен" in checks["script"]["message"]
    assert "не убывает" in checks["topmem"]["message"]


def test_lab4_script_output(labs, tmp_path, fake, ctx_for, run_checks):
    root = tmp_path / "root"
    solve(tmp_path, root)
    (tmp_path / "proc_report.sh").write_text("#!/bin/bash\necho 237\nps -eo comm --sort=-%mem | head -3\n")
    _, checks = run_checks(labs["1.4"], ctx_for(labs["1.4"], workdir=tmp_path, root=root, runner=runner(fake)))
    assert "COMMAND" in checks["script"]["message"]
    os.chmod(tmp_path / "proc_report.sh", 0o644)
    _, checks = run_checks(labs["1.4"], ctx_for(labs["1.4"], workdir=tmp_path, root=root, runner=runner(fake)))
    assert checks["script"]["points"] == 0 and "chmod +x" in checks["script"]["message"]


def test_lab4_no_pacman(labs, tmp_path, fake, ctx_for, run_checks):
    r = fake({}, default=Proc(127, "", ""))
    _, checks = run_checks(labs["1.4"], ctx_for(labs["1.4"], workdir=tmp_path, root=tmp_path, runner=r))
    assert "Arch" in checks["packages"]["message"]
