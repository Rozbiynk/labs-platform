import json
import logging
import re
from datetime import datetime, timezone

import jwt
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .auth import HEADER, AccessVerifier
from .config import Settings
from .db import DB
from .models import ResultIn

MAX_BODY = 256 * 1024
log = logging.getLogger("labs")

# Заголовки безопасности на все ответы. script-src не ограничиваем: Cloudflare вставляет в HTML свой инлайн-скрипт
# (challenge-platform), разный на каждый запрос, — хэш не посчитать, а nonce статике не выдать. Остальное — строго.
SECURITY_HEADERS = {
    "Content-Security-Policy": "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Opener-Policy": "same-origin-allow-popups",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), usb=(), payment=()",
    "Strict-Transport-Security": "max-age=31536000",
}
FETCH_META_VARY = "Sec-Fetch-Dest, Sec-Fetch-Mode, Sec-Fetch-Site"
# Бандлы Material с хэшем в имени не меняются никогда; остальное (HTML, свои assets/*.js|css без хэша) — сверять
# по ETag на каждый запрос. Без своего Cache-Control Cloudflare держал старые файлы 4 часа после выкладки.
HASHED_ASSET = re.compile(r"\.[0-9a-f]{8}\.min\.(?:js|css)$")


def cache_control(path: str) -> str:
    if path.startswith("/api/"):
        return "private, no-cache"
    if HASHED_ASSET.search(path):
        return "public, max-age=31536000, immutable"
    return "no-cache"


def cross_site_blocked(request: Request) -> bool:
    """Fetch Metadata: /api/* с чужого сайта не пускаем (CLI и старые браузеры заголовков не шлют — пропускаем)."""
    if not request.url.path.startswith("/api/"):
        return False
    site = request.headers.get("sec-fetch-site")
    if site is None or site in ("same-origin", "none"):
        return False
    return not (request.method == "GET" and request.headers.get("sec-fetch-mode") == "navigate"
                and request.headers.get("sec-fetch-dest") not in ("object", "embed"))


class BodyLimit:
    """ASGI-обёртка: тело запроса больше MAX_BODY -> 413 (и по Content-Length, и по факту)."""

    def __init__(self, app, limit: int = MAX_BODY):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        for k, v in scope.get("headers", []):
            if k == b"content-length" and v.isdigit() and int(v) > self.limit:
                return await self._reject(send)
        seen = 0

        async def limited():
            nonlocal seen
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > self.limit:
                    raise _TooLarge
            return msg

        try:
            await self.app(scope, limited, send)
        except _TooLarge:
            await self._reject(send)

    @staticmethod
    async def _reject(send):
        body = b'{"detail":"request body too large"}'
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


class _TooLarge(Exception):
    pass


def create_app(settings: Settings | None = None, verifier: AccessVerifier | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    verifier = verifier or AccessVerifier(settings.team_domain, settings.aud)
    labs = json.loads(settings.labs_json.read_text(encoding="utf-8"))
    by_id = {l["id"]: l for l in labs}
    db = DB(settings.db_path)
    if not verifier.configured and not settings.auth_disabled:
        log.warning("CF_TEAM_DOMAIN/CF_ACCESS_AUD не заданы: все запросы, кроме /healthz, получат 401")

    app = FastAPI(title="labs", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def access_jwt(request: Request, call_next):
        if request.url.path == "/healthz":
            return await call_next(request)
        if settings.auth_disabled and request.client and request.client.host == "127.0.0.1":
            return await call_next(request)
        token = request.headers.get(HEADER, "")
        if not token:
            return JSONResponse({"detail": "нужна авторизация Cloudflare Access"}, status_code=401)
        try:
            request.state.identity = verifier.verify(token)
        except (jwt.PyJWTError, OSError) as e:
            log.info("JWT отклонён: %s", type(e).__name__)
            return JSONResponse({"detail": "недействительный токен Access"}, status_code=401)
        return await call_next(request)

    # Объявлен последним — значит, внешний: отказ Fetch Metadata раньше проверки Access, заголовки — на всё.
    @app.middleware("http")
    async def security(request: Request, call_next):
        if cross_site_blocked(request):
            response = JSONResponse({"detail": "запрос с чужого сайта"}, status_code=403)
        else:
            response = await call_next(request)
        for k, v in SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        response.headers.setdefault("Cache-Control", cache_control(request.url.path))
        if request.url.path.startswith("/api/"):
            response.headers["Vary"] = ", ".join(filter(None, [response.headers.get("Vary"), FETCH_META_VARY]))
        return response

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    def lab_public(l):
        return {k: l[k] for k in ("id", "title", "week", "day", "max_points", "pass_percent")}

    def need(l):
        return -(-l["max_points"] * l["pass_percent"] // 100)

    @app.get("/api/labs")
    def list_labs():
        return {"labs": [lab_public(l) for l in labs]}

    @app.get("/api/labs/{lab_id}/checks")
    def lab_checks(lab_id: str):
        lab = by_id.get(lab_id)
        if not lab:
            raise HTTPException(404, "нет такой лабы")
        return lab

    @app.post("/api/results", status_code=201)
    def post_result(r: ResultIn):
        lab = by_id.get(r.lab_id)
        if not lab:
            raise HTTPException(422, f"нет лабы {r.lab_id}")
        if r.max_score != lab["max_points"]:
            raise HTTPException(422, f"max_score должен быть {lab['max_points']}")
        limits = {c["id"]: c["points"] for c in lab["checks"]}
        for ch in r.checks:
            if ch.id not in limits:
                raise HTTPException(422, f"нет проверки {ch.id} в лабе {r.lab_id}")
            if ch.points > limits[ch.id]:
                raise HTTPException(422, f"{ch.id}: больше {limits[ch.id]} баллов")
        if len({ch.id for ch in r.checks}) != len(r.checks):
            raise HTTPException(422, "повторяются проверки")
        r.passed = r.score >= need(lab)  # порог — по метаданным сервера, а не со слов клиента
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        aid = db.add_attempt(r, ts)
        return {"id": aid, "ts": ts, "passed": r.passed}

    @app.get("/api/progress")
    def progress():
        stats = db.progress()
        out = []
        for l in labs:
            s = stats.get(l["id"], {"best_score": None, "attempts": 0, "last_ts": None})
            out.append({
                **lab_public(l), "module": l["module"], "checks": l["checks"], **s,
                "passed": s["best_score"] is not None and s["best_score"] >= need(l),
            })
        return {"labs": out}

    @app.get("/api/attempts")
    def attempts(lab: str = Query(pattern=r"^\d{1,2}\.\d{1,2}$"), limit: int = Query(50, ge=1, le=500)):
        if lab not in by_id:
            raise HTTPException(404, "нет такой лабы")
        return {"lab_id": lab, "attempts": db.attempts(lab, limit)}

    if settings.site_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.site_dir, html=True), name="site")

    return BodyLimit(app)


def asgi():
    logging.basicConfig(level=logging.INFO)
    return create_app()
