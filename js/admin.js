(function () {
  "use strict";

  function $(id) {
    return document.getElementById(id);
  }

  function escapeHtml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function statusLabel(code) {
    var map = {
      new: "Новый",
      quote_sent: "КП отправлено",
      delivery_scheduled: "Доставка запланирована",
      delivering: "В доставке",
      delivered: "Доставлено",
      rejected: "Отклонён",
    };
    return map[code] || code;
  }

  function showPanel(name) {
    document.querySelectorAll("[data-admin-panel]").forEach(function (el) {
      el.hidden = el.getAttribute("data-admin-panel") !== name;
    });
    document.querySelectorAll(".tab[data-tab]").forEach(function (el) {
      el.classList.toggle("is-active", el.getAttribute("data-tab") === name);
    });
  }

  async function requireAdmin() {
    var user = await window.BoyarFreshAPI.me();
    if (user.role !== "admin") throw new Error("Нужна роль администратора");
    return user;
  }

  async function loadSummary() {
    try {
      var data = await window.BoyarFreshAPI.admin.summary();
      $("summary-new-orders").textContent = data.new_orders;
      $("summary-price-requests").textContent = data.new_price_requests;
      $("summary-deliveries").textContent = data.upcoming_deliveries;
      $("summary-review").textContent = data.needs_review;
    } catch (_) {
      $("summary-new-orders").textContent = "—";
      $("summary-price-requests").textContent = "—";
      $("summary-deliveries").textContent = "—";
      $("summary-review").textContent = "—";
    }
  }

  async function loadOrders() {
    var body = $("admin-orders-body");
    body.innerHTML = "<tr><td colspan='6'>Загрузка…</td></tr>";
    try {
      var status = $("admin-order-status").value;
      var data = await window.BoyarFreshAPI.admin.listOrders({
        status: status || undefined,
        page_size: 50,
      });
      var items = data.items || [];
      if (!items.length) {
        body.innerHTML = "<tr><td colspan='6'>Нет заявок</td></tr>";
        return;
      }
      body.innerHTML = items
        .map(function (order) {
          return (
            "<tr>" +
            '<td><button type="button" class="btn btn--ghost btn--small" data-open-order="' +
            order.id +
            '">' +
            escapeHtml(order.number) +
            "</button></td>" +
            "<td>" +
            escapeHtml(order.company || "—") +
            "</td>" +
            "<td>" +
            escapeHtml(order.contact_name || "—") +
            "</td>" +
            "<td>" +
            escapeHtml(order.requested_delivery_date || "—") +
            "</td>" +
            '<td><span class="status-pill">' +
            escapeHtml(statusLabel(order.status)) +
            "</span></td>" +
            "<td>" +
            (order.needs_review ? "да" : "нет") +
            "</td>" +
            "</tr>"
          );
        })
        .join("");
      body.querySelectorAll("[data-open-order]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          openOrder(Number(btn.getAttribute("data-open-order")));
        });
      });
    } catch (err) {
      body.innerHTML = "<tr><td colspan='6'>" + escapeHtml(err.message) + "</td></tr>";
    }
  }

  async function openOrder(id) {
    var panel = $("admin-order-detail");
    panel.hidden = false;
    panel.innerHTML = "<p>Загрузка…</p>";
    try {
      var order = await window.BoyarFreshAPI.admin.getOrder(id);
      var lines = (order.items || [])
        .map(function (item) {
          return (
            "<tr data-product-id=\"" +
            item.product_id +
            "\"><td>" +
            escapeHtml(item.name) +
            "</td><td>" +
            escapeHtml(item.unit || "—") +
            "</td><td>" +
            item.quantity_milli / 1000 +
            '</td><td><input class="form__input" data-price type="number" min="0" step="0.01" placeholder="₽" style="min-height:40px"></td></tr>'
          );
        })
        .join("");
      panel.innerHTML =
        "<h3>Заявка " +
        escapeHtml(order.number) +
        "</h3>" +
        '<p class="panel__text">Статус: ' +
        escapeHtml(statusLabel(order.status)) +
        " · version " +
        order.version +
        "</p>" +
        '<div class="table-wrap"><table class="data-table"><thead><tr><th>Товар</th><th>Ед.</th><th>Кол-во</th><th>Цена продажи</th></tr></thead><tbody>' +
        lines +
        "</tbody></table></div>" +
        '<div class="form" style="margin-top:1rem">' +
        '<label class="form__field"><span class="form__label">Доставка, ₽</span><input id="quote-delivery" class="form__input" type="number" min="0" step="0.01" value="0"></label>' +
        '<label class="form__field"><span class="form__label">Срок действия КП</span><input id="quote-valid" class="form__input" type="date"></label>' +
        '<label class="form__field"><span class="form__label">Условия</span><textarea id="quote-terms" class="form__textarea">Цены действительны до указанной даты. Поставка после согласования.</textarea></label>' +
        '<div style="display:flex;flex-wrap:wrap;gap:0.5rem">' +
        '<button type="button" class="btn btn--primary" data-create-quote>Создать КП</button>' +
        '<button type="button" class="btn btn--secondary" data-next-status>Следующий статус</button>' +
        '<button type="button" class="btn btn--ghost" data-reject>Отклонить</button>' +
        "</div>" +
        '<div id="admin-order-status-msg" hidden></div>' +
        "</div>";

      panel.querySelector("[data-create-quote]").addEventListener("click", async function () {
        var msg = $("admin-order-status-msg");
        try {
          var quoteItems = [];
          panel.querySelectorAll("tbody tr").forEach(function (row) {
            var price = parseFloat(row.querySelector("[data-price]").value);
            if (!isFinite(price)) throw new Error("Заполните цены всех строк");
            quoteItems.push({
              product_id: Number(row.getAttribute("data-product-id")),
              sale_price_minor: Math.round(price * 100),
            });
          });
          if (!$("quote-valid").value) throw new Error("Укажите срок действия КП");
          var delivery = parseFloat($("quote-delivery").value || "0");
          var created = await window.BoyarFreshAPI.admin.createQuote(order.id, {
            version: order.version,
            items: quoteItems,
            delivery_minor: Math.round(delivery * 100),
            valid_until: $("quote-valid").value,
            terms: $("quote-terms").value || null,
          });
          var quote = (created.quotes || []).slice().reverse().find(function (row) {
            return row.state === "draft";
          });
          if (!quote) throw new Error("Черновик КП не найден");
          var sent = await window.BoyarFreshAPI.admin.sendQuote(order.id, quote.id, {
            version: created.version,
          });
          var sentQuote = (sent.quotes || []).slice().reverse().find(function (row) {
            return row.state === "sent";
          });
          msg.hidden = false;
          msg.className = "form__success";
          msg.textContent =
            "КП создано и отмечено отправленным. Итог: " +
            ((sentQuote && sentQuote.total_minor) / 100).toLocaleString("ru-RU") +
            " ₽";
          openOrder(id);
          loadOrders();
        } catch (err) {
          msg.hidden = false;
          msg.className = "form__error";
          msg.textContent = err.message;
        }
      });

      panel.querySelector("[data-next-status]").addEventListener("click", async function () {
        var transitions = {
          quote_sent: "delivery_scheduled",
          delivery_scheduled: "delivering",
          delivering: "delivered",
        };
        var next = transitions[order.status];
        if (!next) {
          alert(order.status === "new" ? "Сначала создайте и отправьте КП" : "Нет следующего статуса");
          return;
        }
        try {
          var current = order;
          if (order.status === "quote_sent") {
            var latestQuote = (order.quotes || []).slice().reverse().find(function (q) {
              return q.state === "sent";
            });
            if (latestQuote) {
              current = await window.BoyarFreshAPI.admin.acceptQuote(order.id, latestQuote.id, {
                version: order.version,
                channel: "phone",
              });
            }
          }
          var payload = {
            status: next,
            version: current.version,
            comment: "Обновлено администратором",
          };
          if (next === "delivery_scheduled") {
            payload.scheduled_delivery_date =
              current.scheduled_delivery_date || current.requested_delivery_date;
          }
          await window.BoyarFreshAPI.admin.setStatus(order.id, payload);
          openOrder(id);
          loadOrders();
        } catch (err) {
          alert(err.message);
        }
      });

      panel.querySelector("[data-reject]").addEventListener("click", async function () {
        var reason = prompt("Причина отклонения (видна клиенту)");
        if (!reason) return;
        try {
          await window.BoyarFreshAPI.admin.setStatus(order.id, {
            status: "rejected",
            version: order.version,
            comment: reason,
          });
          openOrder(id);
          loadOrders();
        } catch (err) {
          alert(err.message);
        }
      });
    } catch (err) {
      panel.innerHTML = '<p class="form__error">' + escapeHtml(err.message) + "</p>";
    }
  }

  async function loadPriceRequests() {
    var body = $("admin-price-body");
    body.innerHTML = "<tr><td colspan='5'>Загрузка…</td></tr>";
    try {
      var data = await window.BoyarFreshAPI.admin.listPriceRequests({ page_size: 50 });
      var items = data.items || [];
      body.innerHTML = items
        .map(function (row) {
          return (
            "<tr>" +
            "<td>" +
            escapeHtml(row.email) +
            "</td>" +
            "<td>" +
            escapeHtml(row.company || "—") +
            "</td>" +
            "<td>" +
            escapeHtml(row.state) +
            "</td>" +
            "<td>" +
            escapeHtml(row.created_at || "") +
            "</td>" +
            '<td><button type="button" class="btn btn--small btn--secondary" data-price-id="' +
            row.id +
            '"' +
            (row.state === "sent" ? " disabled" : "") +
            ">Отметить sent</button></td>" +
            "</tr>"
          );
        })
        .join("") || "<tr><td colspan='5'>Пусто</td></tr>";
      body.querySelectorAll("[data-price-id]").forEach(function (btn) {
        btn.addEventListener("click", async function () {
          try {
            await window.BoyarFreshAPI.admin.patchPriceRequest(Number(btn.getAttribute("data-price-id")), {
              state: "sent",
              admin_note: "Отправлено вручную",
            });
            loadPriceRequests();
          } catch (err) {
            alert(err.message);
          }
        });
      });
    } catch (err) {
      body.innerHTML = "<tr><td colspan='5'>" + escapeHtml(err.message) + "</td></tr>";
    }
  }

  async function loadProducts() {
    var body = $("admin-products-body");
    body.innerHTML = "<tr><td colspan='6'>Загрузка…</td></tr>";
    try {
      var q = $("admin-product-q").value.trim();
      var data = await window.BoyarFreshAPI.admin.listProducts({ q: q || undefined, page_size: 50 });
      var items = data.items || [];
      body.innerHTML = items
        .map(function (p) {
          return (
            "<tr>" +
            "<td>" +
            escapeHtml(p.sku) +
            "</td>" +
            "<td>" +
            escapeHtml(p.name) +
            "</td>" +
            "<td>" +
            escapeHtml(p.unit || "—") +
            "</td>" +
            "<td>" +
            (p.purchase_price_minor != null ? p.purchase_price_minor / 100 : "—") +
            "</td>" +
            "<td>" +
            (p.sale_price_minor != null ? p.sale_price_minor / 100 : "—") +
            "</td>" +
            "<td>" +
            (p.is_active ? "да" : "нет") +
            ' <button type="button" class="btn btn--ghost btn--small" data-toggle-product="' +
            p.id +
            '" data-active="' +
            (p.is_active ? "0" : "1") +
            '">' +
            (p.is_active ? "Выкл" : "Вкл") +
            "</button></td>" +
            "</tr>"
          );
        })
        .join("") || "<tr><td colspan='6'>Пусто</td></tr>";
      body.querySelectorAll("[data-toggle-product]").forEach(function (btn) {
        btn.addEventListener("click", async function () {
          try {
            await window.BoyarFreshAPI.admin.patchProduct(Number(btn.getAttribute("data-toggle-product")), {
              is_active: btn.getAttribute("data-active") === "1",
            });
            loadProducts();
          } catch (err) {
            alert(err.message);
          }
        });
      });
    } catch (err) {
      body.innerHTML = "<tr><td colspan='6'>" + escapeHtml(err.message) + "</td></tr>";
    }
  }

  async function loadCustomers() {
    var body = $("admin-customers-body");
    body.innerHTML = "<tr><td colspan='4'>Загрузка…</td></tr>";
    try {
      var data = await window.BoyarFreshAPI.admin.listCustomers({ page_size: 50 });
      var items = data.items || [];
      body.innerHTML = items
        .map(function (u) {
          return (
            "<tr><td>" +
            escapeHtml(u.email) +
            "</td><td>" +
            escapeHtml(u.company || "—") +
            "</td><td>" +
            escapeHtml(u.contact_name || "—") +
            "</td><td>" +
            escapeHtml(u.phone || "—") +
            "</td></tr>"
          );
        })
        .join("") || "<tr><td colspan='4'>Пусто</td></tr>";
    } catch (err) {
      body.innerHTML = "<tr><td colspan='4'>" + escapeHtml(err.message) + "</td></tr>";
    }
  }

  async function loadSettings() {
    try {
      var data = await window.BoyarFreshAPI.admin.getSettings();
      $("setting-public-prices").checked = Boolean(data.public_prices_enabled);
    } catch (_) {}
  }

  document.addEventListener("DOMContentLoaded", async function () {
    if (!$("admin-root")) return;
    var gate = $("admin-gate");
    var app = $("admin-app");
    try {
      await requireAdmin();
      gate.hidden = true;
      app.hidden = false;
    } catch (_) {
      gate.hidden = false;
      app.hidden = true;
      $("admin-login-form").addEventListener("submit", async function (event) {
        event.preventDefault();
        try {
          await window.BoyarFreshAPI.warmCsrf();
          await window.BoyarFreshAPI.login({
            email: $("admin-login-email").value.trim(),
            password: $("admin-login-password").value,
          });
          location.reload();
        } catch (err) {
          $("admin-login-status").hidden = false;
          $("admin-login-status").className = "form__error";
          $("admin-login-status").textContent = err.message;
        }
      });
      return;
    }

    document.querySelectorAll(".tab[data-tab]").forEach(function (tab) {
      tab.addEventListener("click", function () {
        showPanel(tab.getAttribute("data-tab"));
      });
    });
    showPanel("home");
    loadSummary();
    loadOrders();
    loadPriceRequests();
    loadProducts();
    loadCustomers();
    loadSettings();

    $("admin-order-status").addEventListener("change", loadOrders);
    $("admin-product-search").addEventListener("submit", function (event) {
      event.preventDefault();
      loadProducts();
    });
    $("settings-form").addEventListener("submit", async function (event) {
      event.preventDefault();
      try {
        await window.BoyarFreshAPI.admin.patchSettings({
          public_prices_enabled: $("setting-public-prices").checked,
        });
        $("settings-status").hidden = false;
        $("settings-status").className = "form__success";
        $("settings-status").textContent = "Сохранено";
      } catch (err) {
        $("settings-status").hidden = false;
        $("settings-status").className = "form__error";
        $("settings-status").textContent = err.message;
      }
    });
  });
})();
