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

  function renderCart() {
    var root = $("cart-list");
    var empty = $("cart-empty");
    var summary = $("cart-summary");
    if (!root) return;
    var items = window.BoyarFreshCart.getItems();
    if (!items.length) {
      root.innerHTML = "";
      if (empty) empty.hidden = false;
      if (summary) summary.hidden = true;
      if ($("draft-count")) $("draft-count").textContent = "0";
      if ($("draft-count-side")) $("draft-count-side").textContent = "0";
      return;
    }
    if (empty) empty.hidden = true;
    if (summary) summary.hidden = false;
    root.innerHTML = items
      .map(function (item) {
        var qty = (item.quantity_milli / 1000).toString();
        var media = item.image_path
          ? '<img class="cart-item__image" src="' +
            escapeHtml(item.image_path) +
            '" alt="' +
            escapeHtml(item.name || item.sku) +
            '" width="800" height="600" loading="lazy">'
          : '<div class="cart-item__image cart-item__image--empty" aria-hidden="true">Нет фото</div>';
        return (
          '<div class="cart-item" data-id="' +
          item.product_id +
          '">' +
          '<div class="cart-item__media">' +
          media +
          "</div>" +
          "<div><div class=\"cart-item__title\">" +
          escapeHtml(item.name) +
          '</div><div class="cart-item__meta">' +
          escapeHtml(item.sku) +
          (item.unit ? " · " + escapeHtml(item.unit) : " · единица не подтверждена") +
          "</div></div>" +
          '<div class="qty-input">' +
          '<button type="button" data-dec aria-label="Уменьшить">−</button>' +
          '<input type="number" min="0.001" step="0.001" value="' +
          qty +
          '" aria-label="Количество">' +
          '<button type="button" data-inc aria-label="Увеличить">+</button>' +
          "</div>" +
          '<button type="button" class="btn btn--ghost btn--small" data-remove>Удалить</button>' +
          "</div>"
        );
      })
      .join("");

    root.querySelectorAll(".cart-item").forEach(function (row) {
      var id = Number(row.getAttribute("data-id"));
      var item = items.find(function (entry) {
        return entry.product_id === id;
      });
      var input = row.querySelector("input");
      var step = (item.step_qty_milli || 1000) / 1000;
      row.querySelector("[data-dec]").addEventListener("click", function () {
        var current = parseFloat(input.value) || step;
        var next = Math.max(step, Math.round((current - step) * 1000) / 1000);
        input.value = String(next);
        window.BoyarFreshCart.setQuantity(id, Math.round(next * 1000));
        updateEstimate();
      });
      row.querySelector("[data-inc]").addEventListener("click", function () {
        var current = parseFloat(input.value) || 0;
        var next = Math.round((current + step) * 1000) / 1000;
        input.value = String(next);
        window.BoyarFreshCart.setQuantity(id, Math.round(next * 1000));
        updateEstimate();
      });
      input.addEventListener("change", function () {
        var next = Math.max(step, parseFloat(input.value) || step);
        window.BoyarFreshCart.setQuantity(id, Math.round(next * 1000));
        updateEstimate();
      });
      row.querySelector("[data-remove]").addEventListener("click", function () {
        window.BoyarFreshCart.remove(id);
        renderCart();
        updateEstimate();
      });
    });

    $("draft-count").textContent = String(items.length);
    var side = $("draft-count-side");
    if (side) side.textContent = String(items.length);
    updateEstimate();
  }

  async function updateEstimate() {
    var totalEl = $("estimate-total");
    var noteEl = $("estimate-note");
    if (!totalEl) return;
    var items = window.BoyarFreshCart.toOrderItems();
    if (!items.length) {
      totalEl.textContent = "—";
      if (noteEl) noteEl.textContent = "Добавьте позиции из каталога";
      return;
    }
    try {
      var result = await window.BoyarFreshAPI.estimateOrder({ items: items });
      if (result.total_minor == null) {
        totalEl.textContent = "По запросу";
        if (noteEl) {
          noteEl.textContent =
            result.note ||
            "Стоимость будет рассчитана после обработки заявки. Публичные цены отключены.";
        }
      } else {
        totalEl.textContent =
          (result.total_minor / 100).toLocaleString("ru-RU") + " ₽";
        if (noteEl) {
          noteEl.textContent = result.complete
            ? "Предварительный расчёт по текущим ценам"
            : "Часть позиций без цены — полный итог ещё не определён";
        }
      }
    } catch (_) {
      totalEl.textContent = "По запросу";
      if (noteEl) {
        noteEl.textContent = "Стоимость будет рассчитана после обработки заявки";
      }
    }
  }

  function moscowToday() {
    return new Intl.DateTimeFormat("en-CA", {
      timeZone: "Europe/Moscow",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(new Date());
  }

  function toggleRecurrence() {
    var type = document.querySelector('input[name="recurrence_type"]:checked');
    var block = $("recurrence-fields");
    if (!block) return;
    block.hidden = !(type && type.value === "weekly");
  }

  function accountCredentialsHtml(account) {
    if (!account || !account.created || !account.email || !account.password) return "";
    return (
      '<div class="alert alert--info" style="margin-top:0.85rem">' +
      "<p><strong>Создан кабинет для отслеживания заявки.</strong> Сохраните данные для входа — пароль показывается один раз:</p>" +
      "<p>Email: <code>" +
      escapeHtml(account.email) +
      "</code><br>Пароль: <code>" +
      escapeHtml(account.password) +
      "</code></p>" +
      '<p><a href="/account/">Открыть личный кабинет</a></p>' +
      "</div>"
    );
  }

  async function prefillProfile() {
    try {
      var user = await window.BoyarFreshAPI.me();
      if (user.role === "admin") {
        if ($("auth-needed")) {
          $("auth-needed").hidden = false;
          $("auth-needed").innerHTML =
            "Вы вошли как администратор. Для клиентской заявки выйдите и оформите её от имени клиента.";
        }
        if ($("order-form")) $("order-form").hidden = true;
        return;
      }
      if ($("company") && user.company) $("company").value = user.company;
      if ($("contact_name") && user.contact_name) $("contact_name").value = user.contact_name;
      if ($("phone") && user.phone) {
        $("phone").value = window.BoyarFreshPhone
          ? window.BoyarFreshPhone.format(user.phone)
          : user.phone;
      }
      if ($("email") && user.email) {
        $("email").value = user.email;
        $("email").readOnly = true;
      }
      if ($("address") && user.default_address) $("address").value = user.default_address;
      if ($("auth-needed")) $("auth-needed").hidden = true;
      if ($("order-form")) $("order-form").hidden = false;
    } catch (_) {
      if ($("auth-needed")) $("auth-needed").hidden = true;
      if ($("order-form")) $("order-form").hidden = false;
      if ($("email")) $("email").readOnly = false;
    }
  }

  async function submitOrder(event) {
    event.preventDefault();
    var status = $("order-status");
    var items = window.BoyarFreshCart.getItems();
    if (!items.length) {
      status.hidden = false;
      status.className = "form__error";
      status.textContent = "Черновик пуст — добавьте товары в каталоге";
      return;
    }
    var blocked = items.filter(function (item) {
      return !item.unit;
    });
    if (blocked.length) {
      status.hidden = false;
      status.className = "form__error";
      status.textContent =
        "Нельзя отправить заявку: у части позиций не подтверждена единица измерения";
      return;
    }

    var recurrenceType = document.querySelector('input[name="recurrence_type"]:checked');
    var payload = {
      items: window.BoyarFreshCart.toOrderItems(),
      company: $("company").value.trim(),
      contact_name: $("contact_name").value.trim(),
      phone: $("phone").value.trim(),
      email: $("email").value.trim() || null,
      address: $("address").value.trim(),
      requested_delivery_date: $("requested_delivery_date").value,
      requested_window: $("requested_window").value.trim() || null,
      comment: $("comment").value.trim() || null,
    };

    if (recurrenceType && recurrenceType.value === "weekly") {
      var weekdays = [];
      document.querySelectorAll('input[name="weekday"]:checked').forEach(function (el) {
        weekdays.push(Number(el.value));
      });
      if (!weekdays.length) {
        status.hidden = false;
        status.className = "form__error";
        status.textContent = "Выберите дни недели для регулярной поставки";
        return;
      }
      payload.recurrence = {
        type: "weekly",
        weekdays: weekdays,
        end_date: $("end_date").value || null,
      };
    }

    var key =
      "web-" +
      Date.now() +
      "-" +
      Math.random().toString(36).slice(2, 10);

    try {
      await window.BoyarFreshAPI.warmCsrf();
      var order = await window.BoyarFreshAPI.createOrder(payload, key);
      window.BoyarFreshCart.clear();
      renderCart();
      status.hidden = false;
      status.className = "form__success";
      status.innerHTML =
        "Заявка <strong>" +
        escapeHtml(order.number) +
        "</strong> создана со статусом «Новый»." +
        accountCredentialsHtml(order.account) +
        (order.account
          ? ""
          : ' <a href="/account/">Перейти в личный кабинет</a>');
      if ($("auth-needed")) $("auth-needed").hidden = true;
      if (window.BoyarFresh) window.BoyarFresh.trackEvent("submit_order");
    } catch (err) {
      status.hidden = false;
      status.className = "form__error";
      status.textContent = err.message || "Не удалось отправить заявку";
      if (err.status === 401 && $("auth-needed")) {
        $("auth-needed").hidden = false;
      }
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (!$("cart-list")) return;
    var dateInput = $("requested_delivery_date");
    if (dateInput) {
      dateInput.min = moscowToday();
      if (!dateInput.value) dateInput.value = moscowToday();
    }
    document.querySelectorAll('input[name="recurrence_type"]').forEach(function (el) {
      el.addEventListener("change", toggleRecurrence);
    });
    toggleRecurrence();
    renderCart();
    prefillProfile();
    var form = $("order-form");
    if (form) form.addEventListener("submit", submitOrder);
    document.addEventListener("boyar:cart-changed", renderCart);
  });
})();
