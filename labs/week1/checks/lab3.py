"""Лаба 1.3. Пользователи, группы и права доступа. Только чтение: getent, os.stat."""
import os

from labcheck.checklib import check_answers, mode

DIR = "/srv/lab3"


def _st(ctx, p):
    try:
        return os.stat(ctx.sys(p))
    except OSError:
        return None


def _gid(ctx, name):
    g = ctx.group(name)
    return None if g is None else g["gid"]


def user(ctx):
    pw = ctx.passwd("testuser")
    if not pw:
        return False, "пользователь testuser не найден (getent passwd testuser)"
    problems = []
    if pw["home"] != "/home/testuser":
        problems.append(f"домашний каталог {pw['home']}, нужен /home/testuser")
    if pw["shell"] != "/bin/bash":
        problems.append(f"оболочка {pw['shell']}, нужна /bin/bash")
    if not ctx.sys("/home/testuser").is_dir():
        problems.append("каталога /home/testuser нет (забыт -m)")
    return (False, "; ".join(problems)) if problems else (True, "testuser есть")


def group(ctx):
    g = ctx.group("labgroup")
    if not g:
        return False, "группы labgroup нет"
    pw = ctx.passwd("testuser")
    if "testuser" in g["members"] or (pw and pw["gid"] == g["gid"]):
        return True, "testuser в labgroup"
    return False, "testuser не в labgroup (sudo usermod -aG labgroup testuser)"


def dir(ctx):
    st = _st(ctx, DIR)
    if st is None or not ctx.sys(DIR).is_dir():
        return False, f"нет каталога {DIR}"
    problems = []
    if st.st_uid != ctx.uid:
        problems.append("владелец не ты")
    gid = _gid(ctx, "labgroup")
    if gid is None or st.st_gid != gid:
        problems.append("группа не labgroup")
    m = mode(ctx.sys(DIR)) & 0o7777
    if m != 0o750:
        problems.append(f"права {m:o}, нужно 750")
    return (False, "; ".join(problems)) if problems else (True, "750, ты:labgroup")


def private(ctx):
    p = ctx.sys(f"{DIR}/private.txt")
    st = _st(ctx, f"{DIR}/private.txt")
    if st is None:
        return False, f"нет файла {DIR}/private.txt"
    problems = []
    if st.st_uid != ctx.uid:
        problems.append("владелец не ты")
    m = mode(p) & 0o777
    if m != 0o600:
        problems.append(f"права {m:o}, нужно 600")
    if ctx.can("testuser", p, "r"):
        problems.append("testuser может его прочитать")
    if not ctx.can(ctx.user, p, "r"):
        problems.append("ты сам не можешь его прочитать")
    return (False, "; ".join(problems)) if problems else (True, "закрыт")


def shared(ctx):
    p = ctx.sys(f"{DIR}/shared.txt")
    st = _st(ctx, f"{DIR}/shared.txt")
    if st is None:
        return False, f"нет файла {DIR}/shared.txt"
    problems = []
    gid = _gid(ctx, "labgroup")
    if gid is None or st.st_gid != gid:
        problems.append("группа не labgroup (chgrp labgroup)")
    m = mode(p) & 0o777
    if m != 0o640:
        problems.append(f"права {m:o}, нужно 640")
    if not ctx.can("testuser", p, "r"):
        problems.append("testuser не может читать (проверь группу и x на папке)")
    if ctx.can("testuser", p, "w"):
        problems.append("testuser может писать")
    return (False, "; ".join(problems)) if problems else (True, "группа читает, не пишет")


def tool(ctx):
    p = ctx.path("tool.sh")
    lines = ctx.lines(p)
    if lines is None:
        return False, "нет файла tool.sh"
    problems = []
    if not lines or lines[0].strip() != "#!/bin/bash":
        problems.append("первая строка должна быть #!/bin/bash")
    m = mode(p) & 0o777
    if m != 0o700:
        problems.append(f"права {m:o}, нужно 700")
    return (False, "; ".join(problems)) if problems else (True, "700, шебанг на месте")


def listing(ctx):
    text = ctx.read("listing.txt")
    if text is None:
        return False, "нет файла listing.txt"
    need = ["private.txt", "shared.txt", "-rw-------", "-rw-r-----"]
    miss = [n for n in need if n not in text]
    return (False, "не нашлось: " + ", ".join(miss)) if miss else (True, "листинг верный")


def answers(ctx):
    return check_answers(ctx, [
        (1, 7, [["владел"], ["групп"], ["чита"]]),
        (2, 7, [["x", "исполн", "вход"], ["пап", "каталог"]]),
        (3, 6, [["хеш", "пароль", "пароли"], ["root", "sudo"]]),
    ])
