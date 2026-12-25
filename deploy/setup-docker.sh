#!/usr/bin/env bash
#
# Первичная настройка «Боярский Край Фреш» на сервере.
# nginx + FastAPI, существующий Traefik (proxy/letsencrypt); конфигурация bbmarket не меняется.
#
#   sudo mkdir -p /opt/apps/boyarskiy-kray
#   sudo git clone https://github.com/IgorPylin/boyarkray.git /opt/apps/boyarskiy-kray
#   cd /opt/apps/boyarskiy-kray
#   sudo cp .env.example .env   # заполните SECRET_KEY, ADMIN_*
#   sudo DEPLOY_USER=deploy bash deploy/setup-docker.sh

set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/opt/apps/boyarskiy-kray}"
DEPLOY_USER="${DEPLOY_USER:-deploy}"
HTTP_PORT="${HTTP_PORT:-8080}"

if [ "$(id -u)" -ne 0 ]; then
  echo "Запустите скрипт от root (sudo)." >&2
  exit 1
fi

cd "$PROJECT_DIR"

if [ ! -f .env ]; then
  echo "Создайте .env из .env.example (SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD)." >&2
  exit 1
fi

docker network inspect proxy >/dev/null
compose=(docker compose -f docker-compose.yml -f docker-compose.prod.yml)
"${compose[@]}" config --quiet

echo ">> Создаю папку site/ (только публичная статика)"
mkdir -p site
rsync -a --delete \
  --exclude 'site' \
  --exclude '.git' \
  --exclude '.github' \
  --exclude 'deploy' \
  --exclude 'nginx' \
  --exclude 'backend' \
  --exclude 'docker-compose.yml' \
  --exclude 'docker-compose.prod.yml' \
  --exclude '.gitignore' \
  --exclude '.gitattributes' \
  --exclude '.env' \
  --exclude '.env.*' \
  --exclude '*.md' \
  --exclude 'data' \
  ./ site/

echo ">> Назначаю владельцем папки пользователя $DEPLOY_USER"
if id "$DEPLOY_USER" >/dev/null 2>&1; then
  chown -R "$DEPLOY_USER":"$DEPLOY_USER" "$PROJECT_DIR"
  if getent group docker >/dev/null 2>&1; then
    usermod -aG docker "$DEPLOY_USER" || true
    echo ">> Пользователь $DEPLOY_USER добавлен в группу docker (нужен re-login SSH)"
  fi
fi

echo ">> Открываю порт $HTTP_PORT в ufw (если ufw активен)"
if command -v ufw >/dev/null 2>&1; then
  ufw allow "${HTTP_PORT}/tcp" >/dev/null 2>&1 || true
fi

echo ">> Собираю и запускаю контейнеры"
"${compose[@]}" build
"${compose[@]}" up -d
"${compose[@]}" ps

echo ""
echo "================================================================"
echo " Контейнеры запущены. Проверьте https://www.boyarkray.ru и /health."
echo " Временный HTTP для диагностики: http://<IP_СЕРВЕРА>:${HTTP_PORT}"
echo ""
echo " GitHub Secrets:"
echo "  DEPLOY_PATH=${PROJECT_DIR}/site"
echo "  DEPLOY_APP_PATH=${PROJECT_DIR}"
echo "  DEPLOY_USER=${DEPLOY_USER}"
echo "================================================================"
