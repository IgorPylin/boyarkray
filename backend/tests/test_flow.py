"""Acceptance checks for the wholesale MVP."""

from __future__ import annotations

import json
import re
import uuid
from datetime import timedelta

from app.db import SessionLocal
from app.models import AuthToken, User
from app.services.seed import normalize_email
from app.utils import line_total_minor, moscow_today
from sqlalchemy import func, select
from tests.conftest import auth, login


def _no_key(payload, needle: str) -> None:
    raw = json.dumps(payload, ensure_ascii=False)
    assert needle not in raw


def test_line_total_half_up():
    assert line_total_minor(1, 500) == 1
    assert line_total_minor(10000, 1500) == 15000
    assert line_total_minor(10000, 2000) == 20000


def test_catalog_and_hidden_prices(client):
    categories = client.get("/api/v1/categories")
    assert categories.status_code == 200
    assert len(categories.json()["items"]) == 7
    slugs = {item["slug"] for item in categories.json()["items"]}
    assert slugs == {"vegetables", "greens", "fruit", "exotic", "pickles", "nuts", "dried"}

    public_settings = client.get("/api/v1/settings/public")
    assert public_settings.json() == {"public_prices_enabled": False}

    first = client.get("/api/v1/products", params={"page": 1, "page_size": 100})
    body = first.json()
    assert body["total"] == 102
    assert len(body["items"]) == 100
    second = client.get("/api/v1/products", params={"page": 2, "page_size": 100})
    assert len(second.json()["items"]) == 2
    _no_key(body, "sale_price")
    _no_key(body, "purchase_price")

    greens = client.get("/api/v1/products", params={"category": "greens", "page_size": 100})
    assert greens.json()["total"] == 7
    search = client.get("/api/v1/products", params={"q": "РУККОЛА", "page_size": 100})
    assert search.json()["total"] >= 2

    product_id = body["items"][0]["id"]
    detail = client.get(f"/api/v1/products/{product_id}")
    assert detail.status_code == 200
    _no_key(detail.json(), "sale_price")
    _no_key(detail.json(), "purchase_price")

    admin = login(client, "admin@example.com", "Adminpass123")
    patched = client.patch(
        f"/api/v1/admin/products/{product_id}",
        headers=auth(admin),
        json={"purchase_price_minor": 5000, "sale_price_minor": 10000},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["purchase_price_minor"] == 5000
    hidden = client.get(f"/api/v1/products/{product_id}")
    _no_key(hidden.json(), "sale_price")
    _no_key(hidden.json(), "purchase_price")


def test_price_request_and_auth(client, monkeypatch):
    denied = client.post(
        "/api/v1/price-requests",
        json={"email": "buyer@example.com", "consent": False},
    )
    assert denied.status_code == 422

    created = client.post(
        "/api/v1/price-requests",
        json={
            "email": "Buyer@Example.com",
            "name": "Анна",
            "company": "Кафе",
            "phone": "+7 (999) 111-22-33",
            "consent": True,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    request_id = body["id"]
    assert body["account"]["created"] is True
    assert body["account"]["email"] == "buyer@example.com"
    assert len(body["account"]["password"]) >= 8
    buyer_password = body["account"]["password"]
    buyer_csrf = login(client, "buyer@example.com", buyer_password)
    assert client.post("/api/v1/auth/logout", headers=auth(buyer_csrf)).status_code == 200

    again = client.post(
        "/api/v1/price-requests",
        json={
            "email": "buyer@example.com",
            "name": "Анна",
            "company": "Кафе",
            "consent": True,
        },
    )
    assert again.status_code == 201, again.text
    assert "account" not in again.json()

    admin = login(client, "admin@example.com", "Adminpass123")
    listing = client.get("/api/v1/admin/price-requests", params={"state": "new"})
    assert any(item["id"] == request_id for item in listing.json()["items"])
    marked = client.patch(
        f"/api/v1/admin/price-requests/{request_id}",
        headers=auth(admin),
        json={"state": "sent", "admin_note": "отправлено вручную"},
    )
    assert marked.status_code == 200
    assert marked.json()["state"] == "sent"

    email = f"user-{uuid.uuid4().hex[:8]}@example.com"
    registered = client.post(
        "/api/v1/auth/register",
        headers=auth(admin),
        json={
            "email": email,
            "password": "Customer123",
            "contact_name": "Иван",
            "company": "ООО Ромашка",
            "phone": "+79990000000",
        },
    )
    assert registered.status_code == 201, registered.text
    assert registered.json()["email_verified"] is True
    assert registered.json()["role"] == "customer"

    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email_normalized == normalize_email(email)))
        tokens = db.scalar(
            select(func.count()).select_from(AuthToken).where(AuthToken.user_id == user.id, AuthToken.purpose == "verify")
        )
        assert tokens >= 1
    finally:
        db.close()

    csrf = login(client, email, "Customer123")
    me = client.get("/api/v1/auth/me")
    assert me.json()["email"] == normalize_email(email)
    patched = client.patch(
        "/api/v1/me",
        headers=auth(csrf),
        json={"inn": "7707083893", "default_address": "Москва, склад"},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["inn"] == "7707083893"

    captured: dict[str, str] = {}

    def fake_send(to, subject, body):
        captured["to"] = to
        captured["subject"] = subject
        captured["body"] = body
        return True

    monkeypatch.setattr("app.services.email.send_email", fake_send)
    forgot = client.post("/api/v1/auth/forgot-password", headers=auth(csrf), json={"email": email})
    unknown = client.post(
        "/api/v1/auth/forgot-password",
        headers=auth(csrf),
        json={"email": "missing@example.com"},
    )
    assert forgot.status_code == 200
    assert forgot.json() == unknown.json()
    token = re.search(r"Токен: (\S+)", captured["body"]).group(1)
    reset = client.post(
        "/api/v1/auth/reset-password",
        headers=auth(csrf),
        json={"token": token, "password": "Customer456"},
    )
    assert reset.status_code == 200, reset.text
    login(client, email, "Customer456")

    logged_out = client.post("/api/v1/auth/logout", headers=auth(login(client, email, "Customer456")))
    assert logged_out.status_code == 200
    assert client.get("/api/v1/me").status_code == 401


def test_guest_order_auto_registers(client):
    product = client.get("/api/v1/products", params={"q": "Бананы", "page_size": 10}).json()["items"][0]
    email = f"guest-{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "items": [{"product_id": product["id"], "quantity_milli": 1000}],
        "company": "Кафе Гость",
        "contact_name": "Гость",
        "phone": "+79991234567",
        "email": email,
        "address": "Москва, тестовый адрес",
        "requested_delivery_date": (moscow_today() + timedelta(days=2)).isoformat(),
    }
    key = f"guest-{uuid.uuid4().hex}"
    created = client.post("/api/v1/orders", headers={"Idempotency-Key": key}, json=payload)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["account"]["created"] is True
    assert body["account"]["email"] == email
    password = body["account"]["password"]
    assert client.get("/api/v1/auth/me").json()["email"] == email

    csrf = login(client, email, password)
    client.post("/api/v1/auth/logout", headers=auth(csrf))
    denied = client.post(
        "/api/v1/orders",
        headers={"Idempotency-Key": f"guest-{uuid.uuid4().hex}"},
        json=payload,
    )
    assert denied.status_code == 401


def test_order_quote_and_prices(client):
    email = f"shop-{uuid.uuid4().hex[:8]}@example.com"
    assert client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Customer123", "contact_name": "Мария", "company": "ООО Пример", "phone": "+79991112233"},
    ).status_code == 201
    customer = login(client, email, "Customer123")
    product = client.get("/api/v1/products", params={"q": "Бананы", "page_size": 10}).json()["items"][0]
    product_id = product["id"]

    estimate = client.post(
        "/api/v1/orders/estimate",
        headers=auth(customer),
        json={"items": [{"product_id": product_id, "quantity_milli": 2000}]},
    )
    assert estimate.status_code == 200, estimate.text
    assert estimate.json()["total_minor"] is None
    assert estimate.json()["known_subtotal_minor"] is None
    _no_key(estimate.json(), "sale_price")
    _no_key(estimate.json(), "purchase_price")

    payload = {
        "items": [{"product_id": product_id, "quantity_milli": 2000}],
        "company": "ООО Пример",
        "contact_name": "Мария",
        "phone": "+79991112233",
        "address": "Москва, ул. Пример, 1",
        "requested_delivery_date": (moscow_today() + timedelta(days=3)).isoformat(),
        "requested_window": "09:00-12:00",
        "comment": "Позвонить",
    }
    key = f"idem-{uuid.uuid4().hex}"
    created = client.post("/api/v1/orders", headers=auth(customer, **{"Idempotency-Key": key}), json=payload)
    assert created.status_code == 201, created.text
    order = created.json()
    assert order["status"] == "new"
    assert order["number"].startswith("BK-")
    assert order["total_minor"] is None
    _no_key(order, "purchase_price")
    _no_key(order, "admin_note")

    replay = client.post("/api/v1/orders", headers=auth(customer, **{"Idempotency-Key": key}), json=payload)
    assert replay.status_code == 200, replay.text
    assert replay.json()["id"] == order["id"]
    clash = dict(payload)
    clash["comment"] = "другой"
    conflict = client.post("/api/v1/orders", headers=auth(customer, **{"Idempotency-Key": key}), json=clash)
    assert conflict.status_code == 409

    other_email = f"other-{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/api/v1/auth/register",
        headers=auth(customer),
        json={"email": other_email, "password": "Customer123", "phone": "+79990000001", "contact_name": "Пётр", "company": "Другая"},
    )
    login(client, other_email, "Customer123")
    foreign = client.get(f"/api/v1/orders/{order['id']}")
    assert foreign.status_code == 404

    customer = login(client, email, "Customer123")
    own = client.get(f"/api/v1/orders/{order['id']}")
    assert own.status_code == 200
    _no_key(own.json(), "purchase_price")

    admin = login(client, "admin@example.com", "Adminpass123")
    admin_view = client.get(f"/api/v1/admin/orders/{order['id']}")
    assert admin_view.status_code == 200
    assert "purchase_price_minor_snapshot" in admin_view.text

    skipped = client.post(
        f"/api/v1/admin/orders/{order['id']}/status",
        headers=auth(admin),
        json={"version": order["version"], "status": "delivering"},
    )
    assert skipped.status_code == 409

    valid_until = (moscow_today() + timedelta(days=14)).isoformat()
    quoted = client.post(
        f"/api/v1/admin/orders/{order['id']}/quotes",
        headers=auth(admin),
        json={
            "version": order["version"],
            "delivery_minor": 5000,
            "valid_until": valid_until,
            "terms": "Самовывоз не предлагаем",
            "items": [{"product_id": product_id, "sale_price_minor": 10000}],
        },
    )
    assert quoted.status_code == 201, quoted.text
    quote_body = quoted.json()
    assert quote_body["version"] == order["version"] + 1
    quote = quote_body["quotes"][0]
    assert quote["total_minor"] == 25000
    assert quote["items"][0]["line_total_minor"] == 20000

    sent = client.post(
        f"/api/v1/admin/orders/{order['id']}/quotes/{quote['id']}/send",
        headers=auth(admin),
        json={"version": quote_body["version"]},
    )
    assert sent.status_code == 200, sent.text
    assert sent.json()["status"] == "quote_sent"
    stale = client.post(
        f"/api/v1/admin/orders/{order['id']}/status",
        headers=auth(admin),
        json={"version": order["version"], "status": "rejected", "comment": "поздно"},
    )
    assert stale.status_code == 409

    accepted = client.post(
        f"/api/v1/admin/orders/{order['id']}/quotes/{quote['id']}/accept",
        headers=auth(admin),
        json={"version": sent.json()["version"], "channel": "phone"},
    )
    assert accepted.status_code == 200, accepted.text
    scheduled = client.post(
        f"/api/v1/admin/orders/{order['id']}/status",
        headers=auth(admin),
        json={
            "version": accepted.json()["version"],
            "status": "delivery_scheduled",
            "scheduled_delivery_date": (moscow_today() + timedelta(days=4)).isoformat(),
            "comment": "Согласовано по телефону",
        },
    )
    assert scheduled.status_code == 200, scheduled.text
    delivering = client.post(
        f"/api/v1/admin/orders/{order['id']}/status",
        headers=auth(admin),
        json={"version": scheduled.json()["version"], "status": "delivering"},
    )
    assert delivering.status_code == 200, delivering.text
    delivered = client.post(
        f"/api/v1/admin/orders/{order['id']}/status",
        headers=auth(admin),
        json={"version": delivering.json()["version"], "status": "delivered"},
    )
    assert delivered.status_code == 200, delivered.text
    closed = client.post(
        f"/api/v1/admin/orders/{order['id']}/status",
        headers=auth(admin),
        json={"version": delivered.json()["version"], "status": "rejected", "comment": "нет"},
    )
    assert closed.status_code == 409

    customer = login(client, email, "Customer123")
    visible = client.get(f"/api/v1/orders/{order['id']}")
    assert visible.json()["status"] == "delivered"
    assert visible.json()["total_minor"] == 25000
    _no_key(visible.json(), "purchase_price")
    _no_key(visible.json(), "admin_note")
    assert visible.json()["history"]

    admin = login(client, "admin@example.com", "Adminpass123")
    priced_product = client.patch(
        f"/api/v1/admin/products/{product_id}",
        headers=auth(admin),
        json={"sale_price_minor": 10000, "purchase_price_minor": 4000},
    )
    assert priced_product.status_code == 200, priced_product.text
    enabled = client.patch(
        "/api/v1/admin/settings",
        headers=auth(admin),
        json={"public_prices_enabled": True},
    )
    assert enabled.status_code == 200
    try:
        shown = client.get(f"/api/v1/products/{product_id}")
        assert shown.json()["sale_price_minor"] == 10000
        _no_key(shown.json(), "purchase_price")
        priced = client.post(
            "/api/v1/orders/estimate",
            headers=auth(admin),
            json={"items": [{"product_id": product_id, "quantity_milli": 2000}]},
        )
        assert priced.json()["total_minor"] == 20000
        assert priced.json()["complete"] is True
    finally:
        client.patch(
            "/api/v1/admin/settings",
            headers=auth(admin),
            json={"public_prices_enabled": False},
        )


def test_unit_required_and_recurring(client):
    email = f"cafe-{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Customer123", "contact_name": "Олег", "company": "Столовая", "phone": "+79992223344"},
    )
    customer = login(client, email, "Customer123")
    product = client.get("/api/v1/products", params={"q": "Лайм", "page_size": 10}).json()["items"][0]
    product_id = product["id"]
    admin = login(client, "admin@example.com", "Adminpass123")
    cleared = client.patch(
        f"/api/v1/admin/products/{product_id}",
        headers=auth(admin),
        json={"unit": None},
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["unit"] is None
    customer = login(client, email, "Customer123")
    rejected = client.post(
        "/api/v1/orders",
        headers=auth(customer, **{"Idempotency-Key": f"idem-{uuid.uuid4().hex}"}),
        json={
            "items": [{"product_id": product_id, "quantity_milli": 1000}],
            "company": "Столовая",
            "contact_name": "Олег",
            "phone": "+79992223344",
            "address": "Москва",
            "requested_delivery_date": (moscow_today() + timedelta(days=2)).isoformat(),
        },
    )
    assert rejected.status_code == 400, rejected.text

    admin = login(client, "admin@example.com", "Adminpass123")
    restored = client.patch(
        f"/api/v1/admin/products/{product_id}",
        headers=auth(admin),
        json={"unit": "кг", "min_qty_milli": 1000, "step_qty_milli": 1000},
    )
    assert restored.status_code == 200, restored.text

    delivery = moscow_today() + timedelta(days=10)
    customer = login(client, email, "Customer123")
    created = client.post(
        "/api/v1/orders",
        headers=auth(customer, **{"Idempotency-Key": f"idem-{uuid.uuid4().hex}"}),
        json={
            "items": [{"product_id": product_id, "quantity_milli": 1000}],
            "company": "Столовая",
            "contact_name": "Олег",
            "phone": "+79992223344",
            "address": "Москва, регулярный адрес",
            "requested_delivery_date": delivery.isoformat(),
            "recurrence": {"type": "weekly", "weekdays": [delivery.isoweekday()], "end_date": None},
        },
    )
    assert created.status_code == 201, created.text
    recurring_id = created.json()["recurring_id"]
    assert recurring_id

    admin = login(client, "admin@example.com", "Adminpass123")
    activated = client.patch(
        f"/api/v1/admin/recurring-orders/{recurring_id}",
        headers=auth(admin),
        json={"state": "active"},
    )
    assert activated.status_code == 200, activated.text
    assert activated.json()["state"] == "active"
    assert activated.json()["upcoming_dates"]

    from app.services.recurring import generate_due_orders

    as_of = delivery + timedelta(days=5)  # target = as_of + lead(2) = delivery + 7
    db = SessionLocal()
    try:
        first = generate_due_orders(db, today=as_of)
        db.commit()
        second = generate_due_orders(db, today=as_of)
        db.commit()
    finally:
        db.close()
    assert len(first["created_order_ids"]) == 1
    assert second["created_order_ids"] == []

    customer = login(client, email, "Customer123")
    paused = client.patch(
        f"/api/v1/recurring-orders/{recurring_id}",
        headers=auth(customer),
        json={"state": "paused"},
    )
    assert paused.status_code == 200, paused.text
    assert paused.json()["state"] == "paused"
