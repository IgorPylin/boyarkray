# Боярский Край Фреш

B2B-витрина оптовых поставок овощей, фруктов и зелени для ресторанов, кафе, магазинов и небольших производств Москвы.

Стек: статический frontend (HTML/CSS/JS) + FastAPI + SQLite. Без онлайн-оплаты: заказ = запрос коммерческого предложения.

## Структура

```
boyarkray/
├── index.html                 # главная
├── catalog/                   # каталог
├── order/                     # оформление заявки
├── account/                   # кабинет клиента
├── admin/                     # панель оператора
├── css/ styles.css
├── js/                        # api, cart, catalog, order, account, admin, main
├── assets/
├── backend/                   # FastAPI + SQLAlchemy + Alembic
├── docker-compose.yml         # nginx + api
├── nginx/default.conf
├── deploy/setup-docker.sh
└── .github/workflows/deploy.yml
```

## Локальный просмотр

### Вариант A — Docker (рекомендуется)

```bash
cp .env.example .env
# заполните SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD

mkdir -p site
rsync -a --delete \
  --exclude site --exclude .git --exclude .github --exclude deploy \
  --exclude nginx --exclude backend --exclude docker-compose.yml --exclude docker-compose.prod.yml \
  --exclude '*.md' --exclude .env --exclude data \
  ./ site/

docker compose up --build
```

Откройте http://127.0.0.1:8080

### Вариант B — API отдельно + python http.server

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p /tmp/boyar-data/media/products
DATABASE_URL=sqlite:////tmp/boyar-data/boyarskiy.db \
MEDIA_ROOT=/tmp/boyar-data/media \
ADMIN_EMAIL=admin@example.com \
ADMIN_PASSWORD=Admin12345 \
COOKIE_SECURE=false \
uvicorn app.main:app --reload --port 8000
```

В другом терминале из корня проекта:

```bash
python -m http.server 8765
```

Статика на :8765 не проксирует `/api/` — для полного сценария используйте Docker.

## Основные сценарии

1. Гость открывает каталог, добавляет позиции в черновик (`localStorage`), запрашивает прайс.
2. Клиент регистрируется / входит и отправляет заявку на расчёт КП.
3. Админ в `/admin/` видит заявки и запросы прайса, создаёт КП, ведёт статусы, управляет каталогом.

Публичные цены по умолчанию выключены (`public_prices_enabled=false`).

## Деплой: GitHub → DigitalOcean

На production используется существующий Traefik (сеть `proxy`, resolver `letsencrypt`). Локальный запуск остаётся на порту `8080` без Traefik. Production overlay добавляет HTTPS, сохраняя временный прямой HTTP-доступ на 8080 для диагностики; не используйте его для ввода паролей или персональных данных.

1. Один раз: `deploy/setup-docker.sh` (нужен `.env` на сервере).
2. GitHub Secrets: `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_PATH` (`…/site`), `DEPLOY_APP_PATH` (`…/boyarskiy-kray`), `DEPLOY_SSH_KEY`.
3. Push в `main` синхронизирует статику в `site/`, обновляет `backend/`, оба Compose-файла и Nginx и пересобирает API. SQLite и медиа живут в Docker volume `boyarskiy_data` и не удаляются rsync. Проверки релиза проверяют внутренний Nginx/API, публичную HTTPS-главную, JSON `/health` и редирект apex → www.
4. Workflow не выполняет деплой из других веток, включая ручной запуск. Вручную на production всегда используйте `docker compose -f docker-compose.yml -f docker-compose.prod.yml ...` (обычный `docker compose` только для локального запуска).

Перед синхронизацией workflow проверяет наличие существующего Traefik, совпадение текущего тома `/data` и Compose, публичный Bazaar. При отличиях Compose/Nginx создаёт закрытую резервную копию конфигов, SQLite (online backup, quick_check) и media в `~/.boyarkray-release-backups/` пользователя деплоя вне приложения и `site/`. При неудаче останавливается до rsync. Копии сохраняются; контролируйте свободное место и переносите их в отдельное хранилище по регламенту.

## Домен и HTTPS

1. A-записи `boyarkray.ru` и `www.boyarkray.ru` на IP Droplet. Существующий Traefik должен иметь HTTPS entrypoint `websecure`, resolver `letsencrypt` и сеть `proxy`.
2. До первого релиза этого изменения сверить `docker-compose.prod.yml` и `nginx/default.conf` с реально работающей конфигурацией на сервере. Сохранить резервную копию Compose/Nginx и `.env` вне репозитория, отдельно проверить резервную копию SQLite/медиа. Не копировать `.env` в Git. Проверить `docker compose -f docker-compose.yml -f docker-compose.prod.yml config --quiet`.
3. Существующий `.env` не меняется автоматически. Для HTTPS проверить `COOKIE_SECURE=true`, `PUBLIC_BASE_URL=https://www.boyarkray.ru`, `CORS_ORIGINS=https://www.boyarkray.ru,https://boyarkray.ru`; согласовать переход, если HTTP:8080 пока используется. Новая установка создаёт `.env` с HTTPS по умолчанию. Секреты и пароли не выводить.
4. После проверки снимите публикацию 8080 отдельным согласованным изменением. Никакая проверка релиза больше не зависит от публичного 8080.
5. При сбое восстановите проверенные файлы конфигурации и предыдущий образ/ревизию (не удалять том и не делать `down -v`); повторить внутренние и публичные проверки. После разрешённого выката отдельно проверить `https://bbmarket.live` и доступность из нужных сетей. Успех GitHub Actions не гарантирует доступность из каждой сети РФ.

## Перед продакшеном

- Реальные контакты, юрлицо, условия доставки — после согласования с бизнесом.
- Фото SKU (`assets/images/catalog/` + загрузка в админке).
- SMTP и HTTPS до сбора реальных персональных данных.
- Яндекс.Метрика: `YANDEX_METRIKA_IDS` в `js/main.js` (IP-счётчик и доменный).
- Сменить `SECRET_KEY` и пароль админа.
