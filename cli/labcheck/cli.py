from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime

from . import __version__, client, config, runner

COLOR = sys.stdout.isatty()


def c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def green(t): return c(t, "32")
def red(t): return c(t, "31")
def dim(t): return c(t, "2")
def bold(t): return c(t, "1")


def print_report(lab: dict, res: dict) -> None:
    print(bold(f"Лаба {lab['id']}. {lab['title']}"))
    print(dim(f"папка: {runner.Ctx.for_lab(lab).workdir}"))
    for r in res["_results"]:
        mark = green("✔") if r.ok else red("✘")
        print(f" {mark} {r.title:<40} {r.points:>3}/{r.max_points}")
        if not r.ok:
            print(dim(f"     → {r.message}"))
    verdict = green("ЗАЧЁТ") if res["passed"] else red(f"не зачёт (нужно {res['_need']})")
    print(bold(f"Итого: {res['score']}/{res['max_score']}") + f"  {verdict}")


def send(cfg: config.Config, payload: dict) -> None:
    client.save_local(payload)
    try:
        client.submit(cfg, payload)
        print(green("Результат отправлен.") + dim(f" {cfg.url}/dashboard/"))
        if client.pending():
            sent, errors = client.sync(cfg)
            if sent:
                print(dim(f"Заодно отправлено из очереди: {sent}"))
    except client.ApiError as e:
        n = client.queue(payload)
        print(red(f"Не отправлено: {e}"))
        print(dim(f"Сохранено в очередь ({n} шт.), отправь позже: labcheck sync"))


def cmd_run(args) -> int:
    labs = runner.load_labs()
    if args.all:
        targets = labs
    elif args.lab:
        lab = runner.find_lab(labs, args.lab)
        if not lab:
            print(f"Нет лабы {args.lab}. Список: labcheck list", file=sys.stderr)
            return 2
        targets = [lab]
    else:
        print("Укажи лабу (labcheck run 1.1) или --all", file=sys.stderr)
        return 2
    cfg = config.load()
    rc = 0
    for i, lab in enumerate(targets):
        if i:
            print()
        res = runner.run_lab(lab)
        payload = runner.api_payload(res)
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=1))
        else:
            print_report(lab, res)
        if not args.no_send:
            send(cfg, payload)
        rc = rc or (0 if res["passed"] else 1)
    return rc


def local_time(ts: str | None) -> str:
    if not ts:
        return ""
    try:
        return datetime.fromisoformat(ts).astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return ts[:16]


def fetch_progress(cfg) -> dict[str, dict] | None:
    try:
        return {l["id"]: l for l in client.request(cfg, "GET", "/api/progress")["labs"]}
    except client.ApiError as e:
        print(red(f"Сервер: {e}"), file=sys.stderr)
        return None


def cmd_list(args) -> int:
    labs = runner.load_labs()
    prog = fetch_progress(config.load()) or {}
    for lab in labs:
        p = prog.get(lab["id"], {})
        best = p.get("best_score")
        score = "—" if best is None else f"{best}/{lab['max_points']}"
        mark = green("✔") if p.get("passed") else (red("✘") if best is not None else " ")
        print(f" {mark} {lab['id']:<5} {lab['title']:<55} {score:>7}")
    return 0


def cmd_status(args) -> int:
    prog = fetch_progress(config.load())
    if prog is None:
        return 1
    done = sum(1 for p in prog.values() if p["passed"])
    for p in prog.values():
        best = "—" if p["best_score"] is None else f"{p['best_score']}/{p['max_points']}"
        state = green("зачёт") if p["passed"] else (red("нет") if p["attempts"] else dim("не сдавалась"))
        last = local_time(p["last_ts"])
        print(f" {p['id']:<5} {best:>7}  попыток {p['attempts']:>2}  {last:<16}  {state}")
    print(bold(f"Сдано {done} из {len(prog)}"))
    n = len(client.pending())
    if n:
        print(dim(f"В очереди на отправку: {n} (labcheck sync)"))
    return 0


def cmd_sync(args) -> int:
    n = len(client.pending())
    if not n:
        print("Очередь пуста.")
        return 0
    sent, errors = client.sync(config.load())
    print(f"Отправлено {sent} из {n}.")
    for e in errors:
        print(red(f" {e}"))
    return 0 if sent == n else 1


def cmd_config(args) -> int:
    if args.init:
        try:
            path = config.init()
        except FileExistsError:
            print(f"{config.CONFIG} уже есть", file=sys.stderr)
            return 1
        print(f"Создан {path} (600). Впиши client_id и client_secret.")
        return 0
    cfg = config.load()
    secret = (cfg.client_secret[:4] + "…") if cfg.client_secret else "(нет)"
    print(f"файл:          {cfg.path}{'' if cfg.path.exists() else ' (нет, создай: labcheck config --init)'}")
    print(f"url:           {cfg.url}")
    print(f"client_id:     {cfg.client_id or '(нет)'}")
    print(f"client_secret: {secret}")
    print(f"лабы:          {runner.labs_dir()}")
    print(f"очередь:       {client.PENDING} ({len(client.pending())} шт.)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="labcheck", description="Автопроверка лабораторных DevOps")
    ap.add_argument("--version", action="version", version=f"labcheck {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="лабы и лучший балл").set_defaults(fn=cmd_list)
    r = sub.add_parser("run", help="проверить лабу")
    r.add_argument("lab", nargs="?", help="номер лабы, например 1.3")
    r.add_argument("--all", action="store_true", help="все лабы")
    r.add_argument("--no-send", action="store_true", help="не отправлять на сервер")
    r.add_argument("--json", action="store_true", help="вывести результат в JSON")
    r.set_defaults(fn=cmd_run)
    sub.add_parser("status", help="прогресс с сервера").set_defaults(fn=cmd_status)
    sub.add_parser("sync", help="отправить накопленные результаты").set_defaults(fn=cmd_sync)
    cf = sub.add_parser("config", help="показать или создать конфиг")
    cf.add_argument("--init", action="store_true", help="создать шаблон конфига")
    cf.set_defaults(fn=cmd_config)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except KeyboardInterrupt:
        return 130
