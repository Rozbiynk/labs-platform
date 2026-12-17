import os

from labcheck.checklib import Proc

ANSWERS = """## 1
Закрытый ключ хранится только у меня и его нельзя показывать, а открытый можно класть на любые серверы.
## 2
Пароли подбирают боты перебором, а ключ подобрать невозможно; поэтому отключают вход по паролю.
## 3
known_hosts хранит отпечатки серверов; если отпечаток изменился, возможна подмена сервера (MITM).
"""
BASE = ("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5")
G = "host labserver\nhostname 192.0.2.10\nuser student\nport 22\nidentityfile ~/.ssh/id_ed25519\n"


def env(tmp_path, fake, *, denied="publickey", login=Proc(0, "labcheck-ok\n", ""), key_mode=0o600):
    home = tmp_path / "home"
    ssh = home / ".ssh"
    ssh.mkdir(parents=True)
    os.chmod(ssh, 0o700)
    (ssh / "id_ed25519").write_text("НЕ ЧИТАТЬ")
    os.chmod(ssh / "id_ed25519", key_mode)
    (ssh / "id_ed25519.pub").write_text("ssh-ed25519 AAAAC3Nz test@pc\n")
    (ssh / "config").write_text("Host labserver\n    HostName 192.0.2.10\n    User student\n"
                                "    IdentityFile ~/.ssh/id_ed25519\n")
    work = tmp_path / "lab6"
    work.mkdir()
    (work / "answers.md").write_text(ANSWERS)
    r = fake({
        ("ssh-keygen", "-l"): Proc(0, "256 SHA256:abc test@pc (ED25519)\n", ""),
        ("ssh", "-G", "labserver"): Proc(0, G, ""),
        BASE + ("labserver", "echo labcheck-ok"): login,
        BASE + ("-o", "PubkeyAuthentication=no", "labserver", "true"):
            Proc(255, "", f"student@192.0.2.10: Permission denied ({denied}).\n"),
    }, default=Proc(127, "", ""))
    return dict(workdir=work, home=home, runner=r)


def test_lab6_full(labs, tmp_path, fake, ctx_for, run_checks):
    e = env(tmp_path, fake)
    total, checks = run_checks(labs["1.6"], ctx_for(labs["1.6"], **e))
    assert total == 100, checks
    assert all("id_ed25519" not in " ".join(c) or c[0] in ("ssh-keygen",) or "-G" in c for c in e["runner"].calls)


def test_lab6_password_still_on(labs, tmp_path, fake, ctx_for, run_checks):
    _, checks = run_checks(labs["1.6"], ctx_for(labs["1.6"], **env(tmp_path, fake, denied="publickey,password",
                                                                       key_mode=0o644)))
    assert "PasswordAuthentication no" in checks["nopass"]["message"]
    assert checks["perms"]["points"] == 5


def test_lab6_key_rejected(labs, tmp_path, fake, ctx_for, run_checks):
    login = Proc(255, "", "student@192.0.2.10: Permission denied (publickey,password).\n")
    _, checks = run_checks(labs["1.6"], ctx_for(labs["1.6"], **env(tmp_path, fake, login=login)))
    assert "ssh-add" in checks["keylogin"]["message"]
    assert not checks["nopass"]["ok"] and "сначала" in checks["nopass"]["message"]


def test_lab6_unknown_host(labs, tmp_path, fake, ctx_for, run_checks):
    login = Proc(255, "", "Host key verification failed.\n")
    _, checks = run_checks(labs["1.6"], ctx_for(labs["1.6"], **env(tmp_path, fake, login=login)))
    assert "вручную" in checks["keylogin"]["message"]
