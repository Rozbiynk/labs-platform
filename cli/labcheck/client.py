"""HTTP к API (urllib) и офлайн-очередь pending.json."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import __version__
from .config import STATE, Config

PENDING = STATE / "pending.json"
RESULTS = STATE / "results"
TIMEOUT = 15
# Сколько сетевых сбоев подряд терпим, прежде чем решить, что сеть лежит,
# и прервать проход по очереди.
NET_FAIL_LIMIT = 3
# 4xx, которые НЕ означают «запись отвергнута навсегда»: auth, таймаут, лимит.
_HTTP_RETRYABLE = (401, 403, 408, 429)


class ApiError(Exception):
    pass


def _http_code(e: ApiError) -> int | None:
    m = re.match(r"HTTP (\d{3})", str(e))
    return int(m.group(1)) if m else None


def _is_permanent(e: ApiError) -> bool:
    """Сервер отверг запись навсегда (4xx кроме auth/таймаута/лимита) — повторять бессмысленно."""
    code = _http_code(e)
    return code is not None and 400 <= code < 500 and code not in _HTTP_RETRYABLE


def request(cfg: Config, method: str, path: str, body: dict | None = None) -> dict:
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    req = urllib.request.Request(cfg.url + path, data=data, method=method)
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", f"labcheck/{__version__}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if cfg.has_token:
        req.add_header("CF-Access-Client-Id", cfg.client_id)
        req.add_header("CF-Access-Client-Secret", cfg.client_secret)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            ctype = r.headers.get("Content-Type", "")
            raw = r.read()
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode("utf-8", "replace")
        raise ApiError(f"HTTP {e.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ApiError(f"сервер недоступен: {getattr(e, 'reason', e)}") from None
    if "json" not in ctype:
        # Без токена Access отвечает страницей входа (HTML), а не JSON.
        raise ApiError("ответ не JSON — проверь client_id/client_secret в конфиге (Cloudflare Access)")
    return json.loads(raw)


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def save_local(payload: dict) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = RESULTS / f"{payload['lab_id']}-{stamp}.json"
    _write_json(path, {**payload, "local_ts": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    return path


def pending() -> list[dict]:
    try:
        return json.loads(PENDING.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def queue(payload: dict) -> int:
    # Дедупликация по lab_id: свежая попытка заменяет прежнюю запись этой лабы.
    items = [p for p in pending() if p.get("lab_id") != payload.get("lab_id")]
    items.append(payload)
    _write_json(PENDING, items)
    return len(items)


def submit(cfg: Config, payload: dict) -> dict:
    return request(cfg, "POST", "/api/results", payload)


def sync(cfg: Config) -> tuple[int, list[str]]:
    """Отправить накопленное. Возвращает (отправлено, ошибки); неотправленное остаётся в очереди.

    Сбой одного элемента не блокирует остальные: временная ошибка — элемент
    остаётся в очереди, идём дальше; 4xx — элемент выбрасывается с предупреждением.
    При NET_FAIL_LIMIT сетевых сбоев подряд (с backoff) проход прерывается —
    сеть явно лежит.
    """
    items, left, errors, sent = pending(), [], [], 0
    net_fails = 0
    for i, p in enumerate(items):
        try:
            submit(cfg, p)
            sent += 1
            net_fails = 0
            continue
        except ApiError as e:
            errors.append(f"{p.get('lab_id')}: {e}")
            permanent = _is_permanent(e)
            http = _http_code(e) is not None
        if permanent:
            # Запись отвергнута навсегда — не держим её в очереди вечно.
            continue
        left.append(p)
        if http:
            net_fails = 0  # сервер ответил (5xx/429/...) — сеть есть
            continue
        net_fails += 1
        if net_fails >= NET_FAIL_LIMIT:
            left.extend(items[i + 1:])
            errors.append("сеть недоступна, остальное осталось в очереди")
            break
        time.sleep(min(0.5 * 2 ** (net_fails - 1), 4))  # экспоненциальный backoff
    _write_json(PENDING, left)
    return sent, errors
