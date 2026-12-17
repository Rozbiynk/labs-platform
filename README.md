# labs-platform — платформа лабораторных работ по DevOps

Сайт с заданиями (MkDocs Material), API результатов (FastAPI + SQLite) и CLI `labcheck`, который проверяет задания **на компьютере студента** (только чтение) и отправляет баллы на сервер. Снаружи сервис защищён через Cloudflare Access; приложение дополнительно проверяет JWT `Cf-Access-Jwt-Assertion`.

```
labs/week1/labN-*.md        контент: front matter + теория + задания + спецификация проверок
labs/week1/checks/labN.py   функции проверок (по одной на check.id)
cli/labcheck/               CLI (только стандартная библиотека Python 3.11+)
server/app/                 FastAPI + SQLite
tools/                      build_docs.py (сайт), export_labs.py (метаданные), labmeta.py (разбор лаб)
docs/                       mkdocs.base.yml, главная, страница «Прогресс», стили
deploy/                     Dockerfile, compose.yaml, deploy.sh, юниты бэкапа
tests/                      проверки лаб (фикстуры, подмена команд); server/tests — API
```

## CLI `labcheck`

Установка на ПК:

```bash
pipx install ./cli                 # из клона репозитория; обновить: pipx install --force ./cli
labcheck config --init             # ~/.config/labcheck/config.toml, права 600
```

В конфиге укажите адрес вашего сервера и service token Cloudflare Access:

```toml
url = "https://labs.example.com"
client_id = "….access"
client_secret = "…"
```

Команды: `labcheck list`, `labcheck run 1.3`, `labcheck run --all`, `labcheck status`, `labcheck sync`, `labcheck config`. Флаги `run`: `--no-send` (только локально), `--json`.

* Копия каждого результата сохраняется в `~/.local/state/labcheck/results/`.
* Если сервер недоступен, результат кладётся в `~/.local/state/labcheck/pending.json`; `labcheck sync` (или следующий удачный `run`) отправит накопленное.
* Код проверок и метаданные лаб упаковываются в CLI при сборке (`setup.py` вызывает `tools/export_labs.py --cli`), поэтому после правок лаб выполните `pipx install --force ./cli`.
* `LABCHECK_DEBUG=1` печатает трейсбек при ошибке внутри проверки.

### Необязательно: пакет для Arch / CachyOS (`makepkg`/`yay`)

```bash
# PKGBUILD рядом с клоном (pkgname=labcheck, arch=any, depends=(python), makedepends=(python-build python-installer python-setuptools python-yaml))
build()   { cd "$srcdir/labs-platform/cli" && python -m build --wheel --no-isolation; }
package() { cd "$srcdir/labs-platform/cli" && python -m installer --destdir="$pkgdir" dist/*.whl; }
```

## Добавить лабораторную работу

1. Положить `labs/weekN/labM-тема.md` (front matter как у существующих: `id`, `title`, `week`, `day`, `max_points`, `pass_percent`, `workdir`, `checks`; сумма `points` = `max_points`).
2. Написать `labs/weekN/checks/labM.py`: функция на каждый `check.id`, получает `ctx` (`labcheck.checklib.Ctx`) и возвращает `(ok, message)` или `(ok, message, points)` для частичных баллов. Хелперы: `ctx.path/read/lines/run/passwd/group/can`, `check_answers`, `parse_unit`, `verify_unit`, `dangerous`. Внешние команды — только через `ctx.run` (таймаут, подмена в тестах), без `sudo`.
3. Добавить тест в `tests/` (см. `tests/test_lab5_7.py`: подменённый корень `root=` и `FakeRunner` для команд).
4. Пересобрать и выложить сервер (`deploy/deploy.sh`) и переустановить CLI (`pipx install --force ./cli`).

Раздел «Спецификация для реализации проверок» в `.md` на сайт не попадает; таблица критериев на странице строится из front matter.

## Разработка и тесты

```bash
python -m venv .venv && .venv/bin/pip install -r server/requirements-dev.txt pyyaml mkdocs-material
.venv/bin/pytest -q tests server/tests
python tools/build_docs.py && (cd docs && mkdocs build --strict)        # сайт в build/site

# локальный сервер без Access (пропускает только запросы с 127.0.0.1)
python tools/export_labs.py build/labs.json
cd server && DB_PATH=../build/dev.db LABS_JSON=../build/labs.json SITE_DIR=../build/site AUTH_DISABLED=1 \
  uvicorn --factory app.main:asgi --host 127.0.0.1 --port 8799
LABCHECK_URL=http://127.0.0.1:8799 labcheck run 1.1
```

Эталонные папки лабы 1.1: `python tests/fixtures/make_lab1.py tests/fixtures/out` (full = 100, partial ≈ 59, empty = 0).

## API

| Метод | Путь | Описание |
|---|---|---|
| GET | `/api/labs` | список лаб |
| GET | `/api/labs/{id}/checks` | метаданные лабы и проверок |
| POST | `/api/results` | `{lab_id, score, max_score, passed, checks:[{id, ok, points, message}], client_version, hostname}` |
| GET | `/api/progress` | лучший балл, попытки, последняя дата по каждой лабе |
| GET | `/api/attempts?lab=1.3` | история попыток с проверками |
| GET | `/healthz` | без авторизации (healthcheck контейнера) |

Все маршруты, кроме `/healthz`, требуют валидный `Cf-Access-Jwt-Assertion` (RS256 по ключам `https://<team>.cloudflareaccess.com/cdn-cgi/access/certs`, проверка `aud`, `iss`, срока), иначе `401`. Сервер сам пересчитывает «зачёт» по `pass_percent`, сверяет ID и максимум баллов проверок с метаданными; лимит тела запроса — 256 КБ.

## Деплой (Docker Compose + Cloudflare Access)

1. Скопируйте `deploy/.env.example` в `deploy/.env` (`chmod 600 deploy/.env`) и заполните `CF_TEAM_DOMAIN` и `CF_ACCESS_AUD` из панели Cloudflare Zero Trust -> Access -> Applications.
2. Настройте домен за Cloudflare Proxy:
   - **Через обратный прокси на хосте (Caddy/nginx):** проксируйте трафик домена на `127.0.0.1:${APP_PORT:-8542}` и запустите `deploy/deploy.sh` (или `docker compose -f deploy/compose.yaml up -d --build`).
   - **Через Cloudflare Tunnel:** добавьте `TUNNEL_TOKEN` в `deploy/.env` (public hostname: `http://app:8000`) — `deploy/deploy.sh` автоматически поднимет профиль `--profile tunnel`.
3. Настройте политики Access для веб-пользователей и Service Auth токен (`client_id` / `client_secret`) для `labcheck`.

## Бэкап и восстановление SQLite

В `deploy/` лежат `backup-db.sh`, `backup-db.service` и `backup-db.timer` (онлайн-копия через `sqlite3 .backup` с проверкой `PRAGMA integrity_check` и хранением 14 копий).

Восстановление:

```bash
cd deploy
docker compose stop app
cp data/labs.db data/labs.db.broken-$(date +%F) 2>/dev/null || true
rm -f data/labs.db-wal data/labs.db-shm
cp ~/backups/labs/labs-YYYYMMDD-HHMMSS.db data/labs.db
docker compose start app
```

## Лицензия

MIT
