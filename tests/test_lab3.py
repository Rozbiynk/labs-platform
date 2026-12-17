import os
import pwd

from labcheck.checklib import Proc

ANSWERS = """## 1
640 и rw-r----- значат: владелец читает и пишет, группа только читает, остальные ничего не могут.
## 2
Чтобы открыть файл, нужен бит x (вход) на каждой папке пути. Домашняя папка 700 не пускает testuser, а /srv/lab3 750 пускает группу.
## 3
В /etc/shadow лежат хеши паролей, их можно подбирать, поэтому читать может только root. sudo даёт права root на одну команду, ошибка в ней опасна.
"""


def setup(tmp_path, fake, *, testuser_in_group=True, private_mode=0o600, shared_mode=0o640, dir_mode=0o750):
    me = pwd.getpwuid(os.getuid())
    mygid = os.getgid()
    root = tmp_path / "root"
    (root / "home/testuser").mkdir(parents=True)
    lab3 = root / "srv/lab3"
    lab3.mkdir(parents=True)
    (lab3 / "private.txt").write_text("секрет\n")
    (lab3 / "shared.txt").write_text("общее\n")
    os.chmod(lab3 / "private.txt", private_mode)
    os.chmod(lab3 / "shared.txt", shared_mode)
    os.chmod(lab3, dir_mode)
    work = tmp_path / "lab3"
    work.mkdir()
    (work / "tool.sh").write_text("#!/bin/bash\necho hi\n")
    os.chmod(work / "tool.sh", 0o700)
    (work / "listing.txt").write_text(
        f"-rw------- 1 {me.pw_name} labgroup 13 окт 27 10:00 private.txt\n"
        f"-rw-r----- 1 {me.pw_name} labgroup 11 окт 27 10:00 shared.txt\n")
    (work / "answers.md").write_text(ANSWERS)
    members = "testuser" if testuser_in_group else ""
    # В тесте labgroup — это основная группа, с которой создаются файлы.
    groups = [f"labgroup:x:{mygid}:{members}", "testuser:x:54321:"]
    runner = fake({
        ("getent", "passwd", "testuser"): Proc(0, "testuser:x:54321:54321::/home/testuser:/bin/bash\n", ""),
        ("getent", "passwd", me.pw_name): Proc(0, f"{me.pw_name}:x:{me.pw_uid}:{mygid}::/home/{me.pw_name}:/bin/bash\n", ""),
        ("getent", "group", "labgroup"): Proc(0, groups[0] + "\n", ""),
        ("getent", "group"): Proc(0, "\n".join(groups) + "\n", ""),
        ("getent", "passwd"): Proc(2, "", ""),
    }, default=Proc(127, "", ""))
    return root, work, runner, me.pw_name


def test_lab3_full(labs, tmp_path, fake, ctx_for, run_checks):
    root, work, runner, user = setup(tmp_path, fake)
    total, checks = run_checks(labs["1.3"], ctx_for(labs["1.3"], workdir=work, root=root, runner=runner, user=user))
    assert total == 100, checks


def test_lab3_wrong_modes(labs, tmp_path, fake, ctx_for, run_checks):
    root, work, runner, user = setup(tmp_path, fake, testuser_in_group=False, private_mode=0o644,
                                     shared_mode=0o664, dir_mode=0o755)
    _, checks = run_checks(labs["1.3"], ctx_for(labs["1.3"], workdir=work, root=root, runner=runner, user=user))
    assert not checks["group"]["ok"]
    assert "755" in checks["dir"]["message"]
    assert "testuser может его прочитать" in checks["private"]["message"]
    assert "664" in checks["shared"]["message"]
    assert checks["user"]["ok"] and checks["tool"]["ok"] and checks["listing"]["ok"]


def test_lab3_dir_x_blocks_group(labs, tmp_path, fake, ctx_for, run_checks):
    # Папка 700: файл 640 по группе есть, но testuser не войдёт в каталог.
    root, work, runner, user = setup(tmp_path, fake, dir_mode=0o700)
    _, checks = run_checks(labs["1.3"], ctx_for(labs["1.3"], workdir=work, root=root, runner=runner, user=user))
    assert not checks["shared"]["ok"] and "testuser не может читать" in checks["shared"]["message"]


def test_lab3_nothing(labs, tmp_path, fake, ctx_for, run_checks):
    runner = fake({}, default=Proc(2, "", ""))
    total, _ = run_checks(labs["1.3"], ctx_for(labs["1.3"], workdir=tmp_path, root=tmp_path, runner=runner))
    assert total == 0
