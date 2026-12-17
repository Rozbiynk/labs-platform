import os

from labcheck.checklib import Proc

A5 = """## 1
start запускает сервис сейчас, а enable включает автозапуск при загрузке. После перезагрузки без enable он не запустится.
## 2
daemon-reload заставляет systemd перечитать файлы юнитов, его нужно запускать после любого изменения юнита.
## 3
systemctl status показывает текущее состояние и пару строк, а journalctl -u — полный журнал и историю.
"""
A7 = """## 1
rwxr-x--- это 750: владелец (user) читает, пишет и исполняет, группа читает и исполняет (r-x), остальные ничего.
## 2
status показывает текущее состояние сервиса и хвост лога, а journalctl -u — весь журнал и историю запусков.
## 3
start запускает только сейчас, а enable включает автозапуск после перезагрузки; для постоянной программы enable --now.
"""


def unit5(user, script):
    return f"""[Unit]
Description=clock

[Service]
ExecStart={script}
User={user}
Restart=on-failure
RestartSec=2

[Install]
WantedBy=multi-user.target
"""


def lab5_env(tmp_path, fake, *, nrestarts="1", verify=Proc(0, "", ""), unit=None):
    root, work = tmp_path / "root", tmp_path / "lab5"
    (root / "etc/systemd/system").mkdir(parents=True)
    work.mkdir()
    user = "student"
    (root / "etc/systemd/system/lab-clock.service").write_text(unit or unit5(user, work / "clock.sh"))
    (work / "clock.sh").write_text('#!/bin/bash\nwhile true; do echo "tick $(date +%T)" | tee -a ~/x/clock.log; sleep 10; done\n')
    os.chmod(work / "clock.sh", 0o755)
    (work / "clock.log").write_text("tick 10:00:00\ntick 10:00:10\ntick 10:00:20\n")
    (work / "journal.txt").write_text("\n".join(f"окт 27 10:00:{i}0 pc clock.sh[1]: tick 10:00:{i}0" for i in range(4)))
    (work / "answers.md").write_text(A5)
    r = fake({
        ("systemctl", "is-enabled", "lab-clock.service"): Proc(0, "enabled\n", ""),
        ("systemctl", "is-active", "lab-clock.service"): Proc(0, "active\n", ""),
        ("systemctl", "show", "lab-clock.service"): Proc(0, nrestarts + "\n", ""),
        ("systemd-analyze", "verify"): verify,
    }, default=Proc(127, "", ""))
    return dict(workdir=work, root=root, runner=r, user=user)


def test_lab5_full(labs, tmp_path, fake, ctx_for, run_checks):
    total, checks = run_checks(labs["1.5"], ctx_for(labs["1.5"], **lab5_env(tmp_path, fake)))
    assert total == 100, checks


def test_lab5_partial_unit_and_no_restart(labs, tmp_path, fake, ctx_for, run_checks):
    bad = "[Service]\nExecStart=clock.sh\nUser=root\n"
    env = lab5_env(tmp_path, fake, nrestarts="0", verify=Proc(1, "", "lab-clock.service: Command clock.sh is not absolute"),
                   unit=bad)
    old = env["workdir"] / "clock.log"
    os.utime(old, (1, 1))
    total, checks = run_checks(labs["1.5"], ctx_for(labs["1.5"], **env))
    u = checks["unit_valid"]
    assert u["points"] == 0 and "абсолютный" in u["message"] and "User=root" in u["message"]
    assert "перезапусков 0" in checks["restart"]["message"]
    assert "не менялся" in checks["logfile"]["message"]


def test_lab5_no_systemd_analyze(labs, tmp_path, fake, ctx_for, run_checks):
    env = lab5_env(tmp_path, fake, verify=Proc(127, "", ""))
    _, checks = run_checks(labs["1.5"], ctx_for(labs["1.5"], **env))
    assert checks["unit_valid"]["points"] == 15


def lab7_env(tmp_path, fake, *, calendar="hourly", enabled="enabled"):
    root, work = tmp_path / "root", tmp_path / "lab7"
    (root / "etc/systemd/system").mkdir(parents=True)
    work.mkdir()
    user = "student"
    (root / "etc/systemd/system/lab-uptime.service").write_text(
        f"[Unit]\nDescription=u\n\n[Service]\nType=oneshot\nUser={user}\nExecStart={work}/uptime-log.sh\n")
    (root / "etc/systemd/system/lab-uptime.timer").write_text(
        f"[Unit]\nDescription=t\n\n[Timer]\nOnCalendar={calendar}\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n")
    (work / "uptime-log.sh").write_text('#!/bin/bash\necho "$(date -Is) $(uptime -p)" >> ~/devops/week1/lab7/uptime.log\n')
    os.chmod(work / "uptime-log.sh", 0o700)
    (work / "uptime.log").write_text("2026-10-27T12:00:00+03:00 up 3 hours, 5 minutes\n"
                                     "2026-10-27T12:01:00+03:00 up 3 hours, 6 minutes\n")
    (work / "timers.txt").write_text("NEXT LEFT LAST PASSED UNIT ACTIVATES\n… lab-uptime.timer lab-uptime.service\n")
    (work / "answers.md").write_text(A7)
    r = fake({
        ("systemctl", "is-enabled", "lab-uptime.timer"): Proc(0, enabled + "\n", ""),
        ("systemctl", "is-active", "lab-uptime.timer"): Proc(0, "active\n", ""),
        ("systemd-analyze", "verify"): Proc(0, "", ""),
    }, default=Proc(127, "", ""))
    return dict(workdir=work, root=root, runner=r, user=user)


def test_lab7_full(labs, tmp_path, fake, ctx_for, run_checks):
    total, checks = run_checks(labs["1.7"], ctx_for(labs["1.7"], **lab7_env(tmp_path, fake)))
    assert total == 100, checks


def test_lab7_partial(labs, tmp_path, fake, ctx_for, run_checks):
    env = lab7_env(tmp_path, fake, calendar="daily", enabled="disabled")
    (env["workdir"] / "uptime.log").write_text("Tue Oct 27 12:00 up 3 hours\nTue Oct 27 13:00 up 4 hours\n")
    (env["workdir"] / "answers.md").write_text(A7.split("## 2")[0])
    total, checks = run_checks(labs["1.7"], ctx_for(labs["1.7"], **env))
    assert checks["timer_unit"]["points"] == 9
    assert checks["timer_active"]["points"] == 5
    assert not checks["log"]["ok"] and "date -Is" in checks["log"]["message"]
    assert checks["answers"]["points"] == 10
    assert total == 10 + 15 + 9 + 5 + 0 + 5 + 10
