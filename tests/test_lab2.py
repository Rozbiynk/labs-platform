import random
import subprocess

ANSWERS = """## 1
Знак > перезаписывает файл целиком, а >> дописывает строки в конец. Если перепутать, старое содержимое будет затёрто.
## 2
Символ | передаёт вывод (stdout) одной команды на ввод (stdin) следующей, а > отправляет вывод в файл.
## 3
uniq схлопывает только соседние одинаковые строки, поэтому сначала строки нужно отсортировать через sort.
"""


def make_boot(d):
    rnd = random.Random(1)
    units = ["systemd[1]:", "kernel:", "NetworkManager[812]:", "sddm[900]:", "pipewire[1300]:", "dbus-daemon[700]:",
             "kwin_wayland[1500]:"]
    weights = [40, 30, 20, 12, 8, 5, 3]
    lines = []
    for i in range(150):
        u = rnd.choices(units, weights)[0]
        msg = rnd.choice(["Started thing.", "some Error happened", "an error occurred", "ok", "ERROR: failed to load", "info"])
        lines.append(f"окт 27 10:00:{i % 60:02d} lab-pc {u} {msg}")
    lines.append("-- Boot 123 --")
    (d / "boot.log").write_text("\n".join(lines) + "\n")


def sh(d, cmd):
    subprocess.run(["bash", "-c", cmd], cwd=d, check=True)


def solve(d):
    make_boot(d)
    sh(d, "grep -i error boot.log > errors.txt")
    sh(d, "wc -l < errors.txt > count.txt")
    sh(d, r"awk '{print $5}' boot.log | sed 's/\[[0-9]*\]//' | sed 's/:$//' | sort | uniq -c | sort -rn | head -5 > top_units.txt")
    sh(d, "echo '== report ==' > report.txt && cat count.txt >> report.txt")
    (d / "answers.md").write_text(ANSWERS)


def test_lab2_full(labs, tmp_path, ctx_for, run_checks):
    solve(tmp_path)
    total, checks = run_checks(labs["1.2"], ctx_for(labs["1.2"], workdir=tmp_path))
    assert total == 100, checks


def test_lab2_mistakes(labs, tmp_path, ctx_for, run_checks):
    solve(tmp_path)
    sh(tmp_path, "grep error boot.log > errors.txt")                 # без -i
    sh(tmp_path, "wc -l errors.txt > count.txt")                      # с именем файла
    sh(tmp_path, "awk '{print $5}' boot.log | sort | uniq -c | sort -rn | head -4 > top_units.txt")  # 4 строки
    sh(tmp_path, "echo '== report ==' > report.txt")
    total, checks = run_checks(labs["1.2"], ctx_for(labs["1.2"], workdir=tmp_path))
    assert checks["bootlog"]["ok"] and checks["answers"]["ok"]
    assert not checks["errors"]["ok"] and "ожидалось" in checks["errors"]["message"]
    assert not checks["count"]["ok"] and "только число" in checks["count"]["message"]
    assert not checks["top_units"]["ok"]
    assert not checks["report"]["ok"]
    assert total == 30


def test_lab2_top_units_order(labs, tmp_path, ctx_for, run_checks):
    solve(tmp_path)
    rows = (tmp_path / "top_units.txt").read_text().splitlines()
    (tmp_path / "top_units.txt").write_text("\n".join(reversed(rows)) + "\n")
    _, checks = run_checks(labs["1.2"], ctx_for(labs["1.2"], workdir=tmp_path))
    assert "убыванию" in checks["top_units"]["message"]


def test_lab2_empty(labs, tmp_path, ctx_for, run_checks):
    total, _ = run_checks(labs["1.2"], ctx_for(labs["1.2"], workdir=tmp_path))
    assert total == 0
