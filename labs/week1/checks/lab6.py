"""Лаба 1.6. SSH: вход по ключу. Закрытый ключ не читается — только права и метаданные."""
import re

from labcheck.checklib import check_answers, mode

HOST = "labserver"
SSH_TIMEOUT = 8
BASE = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5"]
HOST_RE = re.compile(r"^\s*host\s+(.*\s)?labserver(\s|$)", re.I | re.M)
DENIED = re.compile(r"Permission denied \(([^)]*)\)")


def _ssh(ctx):
    return ctx.home / ".ssh"


def keypair(ctx):
    priv, pub = _ssh(ctx) / "id_ed25519", _ssh(ctx) / "id_ed25519.pub"
    if not priv.exists() or not pub.exists():
        return False, "нет ~/.ssh/id_ed25519 или ~/.ssh/id_ed25519.pub"
    text = ctx.read(pub) or ""
    if not text.startswith("ssh-ed25519"):
        return False, "id_ed25519.pub не начинается с ssh-ed25519"
    p = ctx.run(["ssh-keygen", "-l", "-f", str(pub)])
    if p.missing:
        return False, "ssh-keygen не найден (sudo pacman -S openssh)"
    if "ED25519" not in p.out:
        return False, "ssh-keygen -l не распознал ключ как ED25519"
    return True, "ключи ed25519 на месте"


def perms(ctx):
    pts, problems = 0, []
    d = mode(_ssh(ctx))
    if d is not None and d & 0o077 == 0:
        pts += 5
    else:
        problems.append(f"~/.ssh: {'нет' if d is None else format(d, 'o')}, нужно 700")
    k = mode(_ssh(ctx) / "id_ed25519")
    if k is not None and k & 0o077 == 0:
        pts += 5
    else:
        problems.append(f"id_ed25519: {'нет' if k is None else format(k, 'o')}, нужно 600")
    return pts == 10, "; ".join(problems), pts


def ssh_g(ctx):
    p = ctx.run(["ssh", "-G", HOST], timeout=SSH_TIMEOUT)
    if p.missing or not p.ok:
        return None
    out = {}
    for line in p.out.splitlines():
        k, _, v = line.partition(" ")
        out.setdefault(k.lower(), []).append(v.strip())
    return out


def config(ctx):
    text = ctx.read(_ssh(ctx) / "config")
    if text is None:
        return False, "нет файла ~/.ssh/config"
    if not HOST_RE.search(text):
        return False, "в ~/.ssh/config нет блока Host labserver"
    g = ssh_g(ctx)
    if g is None:
        return False, "ssh -G labserver завершился с ошибкой (опечатка в config?)"
    problems = []
    hostname = (g.get("hostname") or [""])[0]
    if not hostname or hostname == HOST:
        problems.append("нет HostName (адрес сервера)")
    if not (g.get("user") or [""])[0]:
        problems.append("нет User")
    if not any(f.rstrip("/").endswith("id_ed25519") for f in g.get("identityfile", [])):
        problems.append("IdentityFile не указывает на id_ed25519")
    return (False, "; ".join(problems)) if problems else (True, f"labserver → {hostname}")


def _net_hint(err):
    if "Could not resolve" in err or "No route" in err or "timed out" in err or "Connection refused" in err:
        return "сервер недоступен: проверь сеть, HostName и что sshd запущен"
    if "Host key verification failed" in err:
        return "хост неизвестен: подключись один раз вручную (ssh labserver) и подтверди отпечаток"
    return err.strip().splitlines()[-1][:200] if err.strip() else "ошибка ssh"


def _keylogin(ctx):
    if "keylogin" not in ctx._cache:
        ctx._cache["keylogin"] = ctx.run(BASE + [HOST, "echo labcheck-ok"], timeout=SSH_TIMEOUT)
    return ctx._cache["keylogin"]


def keylogin(ctx):
    p = _keylogin(ctx)
    if p.missing:
        return False, "ssh не найден"
    if p.ok and "labcheck-ok" in p.out:
        return True, "вход по ключу работает"
    if p.timed_out:
        return False, "таймаут подключения: проверь сеть и адрес"
    if "Permission denied" in p.err:
        return False, "ключ не на сервере или закрыт паролем и не добавлен в агент (ssh-add)"
    return False, _net_hint(p.err)


def nopass(ctx):
    k = _keylogin(ctx)
    if not (k.ok and "labcheck-ok" in k.out):
        return False, "сначала должен заработать вход по ключу"
    p = ctx.run(BASE + ["-o", "PubkeyAuthentication=no", HOST, "true"], timeout=SSH_TIMEOUT)
    if p.ok:
        return False, "сервер пустил без ключа — так быть не должно"
    m = DENIED.search(p.err)
    if not m:
        return False, "не удалось проверить: " + _net_hint(p.err)
    methods = [x.strip() for x in m.group(1).split(",")]
    if "password" in methods or "keyboard-interactive" in methods:
        return False, (f"сервер ещё принимает {', '.join(x for x in methods if x != 'publickey')}: "
                       "PasswordAuthentication no (и KbdInteractiveAuthentication no), затем sudo systemctl reload sshd")
    return True, "сервер предлагает только " + ", ".join(methods)


def answers(ctx):
    return check_answers(ctx, [
        (1, 7, [["закрыт", "секрет", "private"], ["открыт", "публичн", "public"]]),
        (2, 7, [["перебор", "подбор", "боты", "утечк", "брутфорс"], ["парол"]]),
        (3, 6, [["отпечат", "fingerprint", "подмен", "mitm"]]),
    ])
