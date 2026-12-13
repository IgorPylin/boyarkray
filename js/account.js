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
    document.querySelectorAll("[data-account-panel]").forEach(function (el) {
      el.hidden = el.getAttribute("data-account-panel") !== name;
    });
    document.querySelectorAll(".tab[data-tab]").forEach(function (el) {
      el.classList.toggle("is-active", el.getAttribute("data-tab") === name);
    });
  }

  async function loadOrders() {
    var root = $("orders-table-body");
    if (!root) return;
    root.innerHTML = '<tr><td colspan="5">Загрузка…</td></tr>';
    try {
      var data = await window.BoyarFreshAPI.listOrders({ page_size: 50 });
      var items = data.items || data || [];
      if (!items.length) {
        root.innerHTML = '<tr><td colspan="5">Заявок пока нет</td></tr>';
        return;
      }
      root.innerHTML = items
        .map(function (order) {
          return (
            "<tr>" +
            "<td><a href=\"#\" data-order-id=\"" +
            order.id +
            '">' +
            escapeHtml(order.number) +
            "</a></td>" +
            "<td>" +
            escapeHtml(order.created_at || "—") +
            "</td>" +
            "<td>" +
            escapeHtml(order.requested_delivery_date || "—") +
            "</td>" +
            '<td><span class="status-pill">' +
            escapeHtml(statusLabel(order.status)) +
            "</span></td>" +
            "<td>" +
            (order.total_minor != null
              ? (order.total_minor / 100).toLocaleString("ru-RU") + " ₽"
              : "По запросу") +
            "</td>" +
            "</tr>"
          );
        })
        .join("");
      root.querySelectorAll("[data-order-id]").forEach(function (link) {
        link.addEventListener("click", function (event) {
          event.preventDefault();
          openOrder(Number(link.getAttribute("data-order-id")));
        });
      });
    } catch (err) {
      root.innerHTML = "<tr><td colspan=\"5\">" + escapeHtml(err.message) + "</td></tr>";
    }
  }

  async function openOrder(id) {
    var panel = $("order-detail");
    if (!panel) return;
    panel.hidden = false;
    panel.innerHTML = "<p>Загрузка…</p>";
    try {
      var order = await window.BoyarFreshAPI.getOrder(id);
      var items = (order.items || [])
        .map(function (item) {
          return (
            "<li>" +
            escapeHtml(item.name) +
            " — " +
            window.BoyarFreshCart.formatQty(item.quantity_milli, item.unit) +
            "</li>"
          );
        })
        .join("");
      var history = (order.history || [])
        .map(function (row) {
          return (
            "<li>" +
            escapeHtml(statusLabel(row.to_status)) +
            (row.public_comment ? ": " + escapeHtml(row.public_comment) : "") +
            "</li>"
          );
        })
        .join("");
      panel.innerHTML =
        "<h3>Заявка " +
        escapeHtml(order.number) +
        '</h3><p class="panel__text">Статус: ' +
        escapeHtml(statusLabel(order.status)) +
        "</p><ul>" +
        items +
        "</ul>" +
        (history ? "<h4>История</h4><ul>" + history + "</ul>" : "") +
        '<p style="margin-top:1rem"><button type="button" class="btn btn--secondary btn--small" data-repeat>Повторить заказ</button></p>';
      panel.querySelector("[data-repeat]").addEventListener("click", function () {
        (order.items || []).forEach(function (item) {
          window.BoyarFreshCart.upsert(
            {
              id: item.product_id,
              sku: item.sku,
              name: item.name,
              unit: item.unit,
              min_qty_milli: item.quantity_milli,
              step_qty_milli: 1000,
            },
            item.quantity_milli
          );
        });
        window.location.href = "/order/";
      });
    } catch (err) {
      panel.innerHTML = '<p class="form__error">' + escapeHtml(err.message) + "</p>";
    }
  }

  async function loadRecurring() {
    var root = $("recurring-list");
    if (!root) return;
    try {
      var data = await window.BoyarFreshAPI.listRecurring();
      var items = data.items || data || [];
      if (!items.length) {
        root.innerHTML = "<p class=\"panel__text\">Регулярных поставок пока нет</p>";
        return;
      }
      root.innerHTML = items
        .map(function (item) {
          return (
            '<div class="panel" style="margin-bottom:0.75rem">' +
            "<strong>#" +
            item.id +
            "</strong> · " +
            escapeHtml(item.state) +
            "<div class=\"panel__text\">" +
            escapeHtml(item.address || "") +
            "</div>" +
            '<div style="display:flex;gap:0.5rem;flex-wrap:wrap">' +
            '<button type="button" class="btn btn--ghost btn--small" data-recurring="' +
            item.id +
            '" data-state="paused">Пауза</button>' +
            '<button type="button" class="btn btn--ghost btn--small" data-recurring="' +
            item.id +
            '" data-state="active">Возобновить</button>' +
            '<button type="button" class="btn btn--ghost btn--small" data-recurring="' +
            item.id +
            '" data-state="stopped">Прекратить</button>' +
            "</div></div>"
          );
        })
        .join("");
      root.querySelectorAll("[data-recurring]").forEach(function (btn) {
        btn.addEventListener("click", async function () {
          try {
            await window.BoyarFreshAPI.patchRecurring(Number(btn.getAttribute("data-recurring")), {
              state: btn.getAttribute("data-state"),
            });
            loadRecurring();
          } catch (err) {
            alert(err.message);
          }
        });
      });
    } catch (err) {
      root.innerHTML = '<p class="form__error">' + escapeHtml(err.message) + "</p>";
    }
  }

  async function loadProfile() {
    try {
      var user = await window.BoyarFreshAPI.me();
      $("profile-email").value = user.email || "";
      $("profile-name").value = user.contact_name || "";
      $("profile-company").value = user.company || "";
      $("profile-phone").value = user.phone || "";
      $("profile-address").value = user.default_address || "";
      $("profile-inn").value = user.inn || "";
    } catch (_) {}
  }

  async function saveProfile(event) {
    event.preventDefault();
    var status = $("profile-status");
    try {
      await window.BoyarFreshAPI.updateMe({
        contact_name: $("profile-name").value.trim() || null,
        company: $("profile-company").value.trim() || null,
        phone: $("profile-phone").value.trim() || null,
        default_address: $("profile-address").value.trim() || null,
        inn: $("profile-inn").value.trim() || null,
      });
      status.hidden = false;
      status.className = "form__success";
      status.textContent = "Профиль сохранён";
    } catch (err) {
      status.hidden = false;
      status.className = "form__error";
      status.textContent = err.message;
    }
  }

  function bindAuthForms() {
    var loginForm = $("login-form");
    var registerForm = $("register-form");
    if (loginForm) {
      loginForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        var status = $("login-status");
        try {
          await window.BoyarFreshAPI.warmCsrf();
          await window.BoyarFreshAPI.login({
            email: $("login-email").value.trim(),
            password: $("login-password").value,
          });
          location.reload();
        } catch (err) {
          status.hidden = false;
          status.className = "form__error";
          status.textContent = err.message;
        }
      });
    }
    if (registerForm) {
      registerForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        var status = $("register-status");
        try {
          await window.BoyarFreshAPI.warmCsrf();
          await window.BoyarFreshAPI.register({
            email: $("register-email").value.trim(),
            password: $("register-password").value,
            contact_name: $("register-name").value.trim() || null,
            company: $("register-company").value.trim() || null,
            phone: $("register-phone").value.trim() || null,
          });
          status.hidden = false;
          status.className = "form__success";
          status.textContent = "Аккаунт создан. Можно войти.";
        } catch (err) {
          status.hidden = false;
          status.className = "form__error";
          status.textContent = err.message;
        }
      });
    }
    function bindLogout(id) {
      var logoutBtn = $(id);
      if (!logoutBtn) return;
      logoutBtn.addEventListener("click", async function () {
        try {
          await window.BoyarFreshAPI.logout();
        } catch (_) {}
        location.reload();
      });
    }
    bindLogout("logout-btn");
    bindLogout("logout-btn-admin");
  }

  document.addEventListener("DOMContentLoaded", async function () {
    if (!$("account-root")) return;
    bindAuthForms();
    document.querySelectorAll(".tab[data-tab]").forEach(function (tab) {
      tab.addEventListener("click", function () {
        showPanel(tab.getAttribute("data-tab"));
      });
    });
    try {
      var user = await window.BoyarFreshAPI.me();
      if (user.role === "admin") {
        $("account-guest").hidden = true;
        $("account-user").hidden = true;
        var adminGate = $("account-admin-gate");
        if (adminGate) adminGate.hidden = false;
        document.querySelectorAll("[data-user-label]").forEach(function (el) {
          el.textContent = user.contact_name || user.email || "администратор";
        });
        return;
      }
      $("account-guest").hidden = true;
      $("account-user").hidden = false;
      document.querySelectorAll("[data-user-label]").forEach(function (el) {
        el.textContent = user.contact_name || user.email || "клиент";
      });
      showPanel("orders");
      loadOrders();
      loadRecurring();
      loadProfile();
      var profileForm = $("profile-form");
      if (profileForm) profileForm.addEventListener("submit", saveProfile);
    } catch (_) {
      $("account-guest").hidden = false;
      $("account-user").hidden = true;
      var adminGate = $("account-admin-gate");
      if (adminGate) adminGate.hidden = true;
    }
  });
})();
