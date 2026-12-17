#!/usr/bin/env bash
# Выкладка на сервере: обновить код (если есть git-remote) и пересобрать контейнер.
set -euo pipefail
# Используем sudo для docker, если у пользователя нет прав на docker.sock
docker() { if [ -w /var/run/docker.sock ]; then command docker "$@"; else sudo docker "$@"; fi; }
cd "$(dirname "$0")"
if git -C .. rev-parse --abbrev-ref --symbolic-full-name '@{u}' >/dev/null 2>&1; then
  git -C .. pull --ff-only
fi
[ -f .env ] || { echo "нет deploy/.env (см. .env.example)"; exit 1; }
mkdir -p data
profiles=()
grep -qE '^TUNNEL_TOKEN=.+' .env && profiles=(--profile tunnel)
docker compose "${profiles[@]}" up -d --build --remove-orphans
docker image prune -f >/dev/null
for _ in $(seq 1 30); do
  state=$(docker inspect -f '{{.State.Health.Status}}' labs-app-1 2>/dev/null || echo none)
  [ "$state" = healthy ] && break
  sleep 2
done
docker compose "${profiles[@]}" ps
echo "app: $state"
[ "$state" = healthy ]
