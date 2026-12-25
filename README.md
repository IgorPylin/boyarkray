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
  --exclude nginx --exclude backend --exclude docker-compose.yml \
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

На сервере уже может работать Traefik (bbmarket). Этот стек поднимается отдельно на порту `8080`.

1. Один раз: `deploy/setup-docker.sh` (нужен `.env` на сервере).
2. GitHub Secrets: `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_PATH` (`…/site`), `DEPLOY_APP_PATH` (`…/boyarskiy-kray`), `DEPLOY_SSH_KEY`.
3. Push в `main` синхронизирует статику в `site/`, обновляет `backend/` и пересобирает API. SQLite и медиа живут в Docker volume `boyarskiy_data` и не удаляются rsync.

## Домен и HTTPS

1. A-запись на IP Droplet.
2. В `docker-compose.yml` уберите `ports`, включите Traefik-лейблы.
3. `COOKIE_SECURE=true`, обновите `PUBLIC_BASE_URL` и `CORS_ORIGINS`.
4. Закройте порт 8080.

## Перед продакшеном

- Реальные контакты, юрлицо, условия доставки — после согласования с бизнесом.
- Фото SKU (`assets/images/catalog/` + загрузка в админке).
- SMTP и HTTPS до сбора реальных персональных данных.
- Яндекс.Метрика: `YANDEX_METRIKA_IDS` в `js/main.js` (IP-счётчик и доменный).
- Сменить `SECRET_KEY` и пароль админа.
