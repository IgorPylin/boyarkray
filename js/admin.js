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

  var priceState = {
    page: 1,
    pageSize: 30,
  };

  async function loadPriceRequests() {
    var body = $("admin-price-body");
    var meta = $("admin-price-meta");
    var pager = $("admin-price-pagination");
    body.innerHTML = "<tr><td colspan='7'>Загрузка…</td></tr>";
    try {
      var q = $("admin-price-q") ? $("admin-price-q").value.trim() : "";
      var state = $("admin-price-state") ? $("admin-price-state").value : "";
      var data = await window.BoyarFreshAPI.admin.listPriceRequests({
        q: q || undefined,
        state: state || undefined,
        page: priceState.page,
        page_size: priceState.pageSize,
      });
      var items = data.items || [];
      var total = data.total || 0;
      var pages = Math.max(1, Math.ceil(total / priceState.pageSize) || 1);
      if (priceState.page > pages) {
        priceState.page = pages;
        return loadPriceRequests();
      }
      if (meta) {
        meta.textContent = total
          ? "Показаны " +
            ((priceState.page - 1) * priceState.pageSize + 1) +
            "–" +
            Math.min(priceState.page * priceState.pageSize, total) +
            " из " +
            total
          : "Запросов не найдено";
      }
      body.innerHTML = items
        .map(function (row) {
          return (
            "<tr>" +
            "<td>" +
            escapeHtml(formatDateTime(row.created_at)) +
            "</td>" +
            "<td>" +
            escapeHtml(row.email || "—") +
            "</td>" +
            "<td>" +
            escapeHtml(row.phone || "—") +
            "</td>" +
            "<td>" +
            escapeHtml(row.name || "—") +
            "</td>" +
            "<td>" +
            escapeHtml(row.company || "—") +
            "</td>" +
            '<td><span class="status-pill">' +
            escapeHtml(priceStateLabel(row.state)) +
            "</span></td>" +
            '<td><button type="button" class="btn btn--ghost btn--small" data-open-price="' +
            row.id +
            '">Открыть</button></td>' +
            "</tr>"
          );
        })
        .join("") || "<tr><td colspan='7'>Пусто</td></tr>";
      body.querySelectorAll("[data-open-price]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          openPriceRequest(Number(btn.getAttribute("data-open-price")));
        });
      });
      if (pager) {
        if (pages <= 1) {
          pager.innerHTML = "";
        } else {
          pager.innerHTML =
            '<button type="button" class="btn btn--ghost btn--small" data-price-prev' +
            (priceState.page <= 1 ? " disabled" : "") +
            ">Назад</button>" +
            '<span class="catalog-status">Стр. ' +
            priceState.page +
            " из " +
            pages +
            "</span>" +
            '<button type="button" class="btn btn--ghost btn--small" data-price-next' +
            (priceState.page >= pages ? " disabled" : "") +
            ">Вперёд</button>";
          var prev = pager.querySelector("[data-price-prev]");
          var next = pager.querySelector("[data-price-next]");
          if (prev) {
            prev.addEventListener("click", function () {
              priceState.page -= 1;
              loadPriceRequests();
            });
          }
          if (next) {
            next.addEventListener("click", function () {
              priceState.page += 1;
              loadPriceRequests();
            });
          }
        }
      }
    } catch (err) {
      body.innerHTML = "<tr><td colspan='7'>" + escapeHtml(err.message) + "</td></tr>";
      if (meta) meta.textContent = "Ошибка загрузки";
    }
  }

  function renderPriceDetail(row) {
    var root = $("admin-price-detail");
    if (!root) return;
    $("admin-price-modal-title").textContent = "Запрос прайса #" + row.id;
    var emailLink = row.email
      ? '<a href="mailto:' + escapeHtml(row.email) + '">' + escapeHtml(row.email) + "</a>"
      : "—";
    var phoneLink = row.phone
      ? '<a href="tel:' + escapeHtml(String(row.phone).replace(/[^\d+]/g, "")) + '">' + escapeHtml(row.phone) + "</a>"
      : "—";
    root.innerHTML =
      '<div class="admin-price-detail-grid">' +
      '<div class="panel" style="margin:0">' +
      "<p class=\"panel__text\"><strong>Статус:</strong> " +
      escapeHtml(priceStateLabel(row.state)) +
      "</p>" +
      "<p class=\"panel__text\"><strong>Создан:</strong> " +
      escapeHtml(formatDateTime(row.created_at)) +
      "</p>" +
      "<p class=\"panel__text\"><strong>Отправлен:</strong> " +
      escapeHtml(formatDateTime(row.sent_at)) +
      "</p>" +
      "<p class=\"panel__text\"><strong>Согласие:</strong> " +
      escapeHtml(formatDateTime(row.consent_at)) +
      "</p>" +
      (row.customer_id
        ? "<p class=\"panel__text\"><strong>Клиент в системе:</strong> id " + row.customer_id + "</p>"
        : "<p class=\"panel__text\"><strong>Клиент в системе:</strong> нет (гость)</p>") +
      "</div>" +
      '<div class="panel" style="margin:0">' +
      "<p class=\"panel__text\"><strong>Email:</strong> " +
      emailLink +
      "</p>" +
      "<p class=\"panel__text\"><strong>Телефон:</strong> " +
      phoneLink +
      "</p>" +
      "<p class=\"panel__text\"><strong>Имя:</strong> " +
      escapeHtml(row.name || "—") +
      "</p>" +
      "<p class=\"panel__text\"><strong>Компания:</strong> " +
      escapeHtml(row.company || "—") +
      "</p>" +
      "</div>" +
      "</div>" +
      '<form class="form" id="admin-price-detail-form" style="margin-top:1rem">' +
      '<label class="form__field"><span class="form__label">Заметка администратора</span>' +
      '<textarea class="form__textarea" id="admin-price-note" rows="4" maxlength="4000">' +
      escapeHtml(row.admin_note || "") +
      "</textarea></label>" +
      '<div style="display:flex;flex-wrap:wrap;gap:0.5rem">' +
      '<button type="submit" class="btn btn--secondary">Сохранить заметку</button>' +
      (row.state !== "sent"
        ? '<button type="button" class="btn btn--primary" id="admin-price-mark-sent">Отметить как отправленный</button>'
        : "") +
      "</div>" +
      '<div id="admin-price-detail-status" hidden></div>' +
      "</form>";

    $("admin-price-detail-form").addEventListener("submit", async function (event) {
      event.preventDefault();
      var status = $("admin-price-detail-status");
      try {
        var saved = await window.BoyarFreshAPI.admin.patchPriceRequest(row.id, {
          admin_note: $("admin-price-note").value.trim() || null,
        });
        setStatus(status, true, "Заметка сохранена");
        renderPriceDetail(saved);
        loadPriceRequests();
        loadSummary();
      } catch (err) {
        setStatus(status, false, err.message);
      }
    });

    var markBtn = $("admin-price-mark-sent");
    if (markBtn) {
      markBtn.addEventListener("click", async function () {
        var status = $("admin-price-detail-status");
        try {
          var saved = await window.BoyarFreshAPI.admin.patchPriceRequest(row.id, {
            state: "sent",
            admin_note: $("admin-price-note").value.trim() || row.admin_note || "Отправлено вручную",
          });
          setStatus(status, true, "Запрос отмечен как отправленный");
          renderPriceDetail(saved);
          loadPriceRequests();
          loadSummary();
        } catch (err) {
          setStatus(status, false, err.message);
        }
      });
    }
  }

  async function openPriceRequest(id) {
    openModal("admin-price-modal");
    $("admin-price-detail").innerHTML = '<p class="catalog-status">Загрузка…</p>';
    try {
      var row = await window.BoyarFreshAPI.admin.getPriceRequest(id);
      renderPriceDetail(row);
    } catch (err) {
      $("admin-price-detail").innerHTML = '<p class="form__error">' + escapeHtml(err.message) + "</p>";
    }
  }

  var catalogState = {
    categories: [],
    productsPage: 1,
    productsPageSize: 50,
    categoryFilter: "",
    viewMode: "table",
    products: [],
  };

  function openModal(id) {
    var modal = $(id);
    if (!modal) return;
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
  }

  function anyAdminModalOpen() {
    return ["admin-category-modal", "admin-product-modal", "admin-price-modal"].some(function (id) {
      var modal = $(id);
      return modal && modal.classList.contains("is-open");
    });
  }

  function closeModal(id) {
    var modal = $(id);
    if (!modal) return;
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
    if (!anyAdminModalOpen()) {
      document.body.style.overflow = "";
    }
  }

  function formatDateTime(value) {
    if (!value) return "—";
    try {
      return new Date(value).toLocaleString("ru-RU");
    } catch (_) {
      return String(value);
    }
  }

  function priceStateLabel(state) {
    if (state === "new") return "Новый";
    if (state === "sent") return "Отправлен";
    return state || "—";
  }

  function rubToMinor(value) {
    if (value === "" || value == null) return null;
    var num = parseFloat(String(value).replace(",", "."));
    if (!isFinite(num)) return null;
    return Math.round(num * 100);
  }

  function qtyToMilli(value) {
    if (value === "" || value == null) return null;
    var num = parseFloat(String(value).replace(",", "."));
    if (!isFinite(num) || num <= 0) return null;
    return Math.round(num * 1000);
  }

  function milliToQty(value) {
    if (value == null) return "";
    return String(Number(value) / 1000);
  }

  function setStatus(el, ok, message) {
    if (!el) return;
    el.hidden = false;
    el.className = ok ? "form__success" : "form__error";
    el.textContent = message;
  }

  function fillCategorySelects() {
    var productSelect = $("product-category");
    var options = catalogState.categories
      .map(function (cat) {
        return (
          '<option value="' +
          cat.id +
          '" data-slug="' +
          escapeHtml(cat.slug) +
          '">' +
          escapeHtml(cat.name) +
          (cat.is_active ? "" : " (выкл)") +
          "</option>"
        );
      })
      .join("");
    if (productSelect) {
      var selected = productSelect.value;
      productSelect.innerHTML = options || '<option value="">Нет категорий</option>';
      if (selected) productSelect.value = selected;
    }
    var hiddenFilter = $("admin-product-category-filter");
    if (hiddenFilter) hiddenFilter.value = catalogState.categoryFilter || "";
  }

  function renderCategoryTags() {
    var root = $("admin-category-tags");
    if (!root) return;
    var html =
      '<button type="button" class="chip' +
      (!catalogState.categoryFilter ? " is-active" : "") +
      '" data-filter-category="" aria-pressed="' +
      (!catalogState.categoryFilter ? "true" : "false") +
      '">Все</button>';
    catalogState.categories.forEach(function (cat) {
      var active = catalogState.categoryFilter === cat.slug;
      html +=
        '<button type="button" class="chip admin-cat-chip' +
        (active ? " is-active" : "") +
        (cat.is_active ? "" : " is-inactive") +
        '" data-filter-category="' +
        escapeHtml(cat.slug) +
        '" data-edit-category="' +
        cat.id +
        '" aria-pressed="' +
        (active ? "true" : "false") +
        '" title="Нажмите, чтобы изменить">' +
        escapeHtml(cat.name) +
        "</button>";
    });
    root.innerHTML = html;
    root.querySelectorAll("[data-edit-category]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        openCategoryEditor(Number(btn.getAttribute("data-edit-category")));
      });
    });
    var allBtn = root.querySelector('[data-filter-category=""]');
    if (allBtn) {
      allBtn.addEventListener("click", function () {
        catalogState.categoryFilter = "";
        catalogState.productsPage = 1;
        fillCategorySelects();
        renderCategoryTags();
        loadProducts();
      });
    }
  }

  function openCategoryEditor(id) {
    var cat = catalogState.categories.find(function (row) {
      return Number(row.id) === Number(id);
    });
    if (!cat) return;
    resetCategoryForm();
    $("category-id").value = String(cat.id);
    $("category-name").value = cat.name || "";
    $("category-slug").value = cat.slug || "";
    $("category-sort").value = String(cat.sort_order || 0);
    $("category-active").checked = Boolean(cat.is_active);
    $("admin-category-form-title").textContent = "Категория · " + cat.name;
    catalogState.categoryFilter = cat.slug;
    catalogState.productsPage = 1;
    fillCategorySelects();
    renderCategoryTags();
    loadProducts();
    openModal("admin-category-modal");
    $("category-name").focus();
  }

  function setViewMode(mode) {
    catalogState.viewMode = mode === "cards" ? "cards" : "table";
    var tableWrap = $("admin-products-table-wrap");
    var cards = $("admin-products-cards");
    if (tableWrap) tableWrap.hidden = catalogState.viewMode !== "table";
    if (cards) cards.hidden = catalogState.viewMode !== "cards";
    document.querySelectorAll("[data-view-mode]").forEach(function (btn) {
      var active = btn.getAttribute("data-view-mode") === catalogState.viewMode;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
    renderProductsView();
  }

  function bindProductEditButtons(root) {
    if (!root) return;
    root.querySelectorAll("[data-edit-product]").forEach(function (btn) {
      btn.addEventListener("click", function (event) {
        event.stopPropagation();
        openProduct(Number(btn.getAttribute("data-edit-product")));
      });
    });
    root.querySelectorAll("[data-open-product]").forEach(function (el) {
      el.addEventListener("click", function () {
        openProduct(Number(el.getAttribute("data-open-product")));
      });
      el.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          openProduct(Number(el.getAttribute("data-open-product")));
        }
      });
    });
  }

  function renderProductsView() {
    var items = catalogState.products || [];
    var body = $("admin-products-body");
    var cards = $("admin-products-cards");
    if (catalogState.viewMode === "table" && body) {
      body.innerHTML = items
        .map(function (p) {
          var thumb = p.image_path
            ? '<img src="' +
              escapeHtml(p.image_path) +
              '" alt="" width="48" height="36" style="width:48px;height:36px;object-fit:contain;background:#f3f5ef;border-radius:6px">'
            : "—";
          return (
            '<tr class="admin-product-row" data-open-product="' +
            p.id +
            '" tabindex="0" role="button" aria-label="Открыть товар ' +
            escapeHtml(p.sku) +
            '">' +
            "<td>" +
            thumb +
            "</td>" +
            "<td>" +
            escapeHtml(p.sku) +
            "</td>" +
            "<td>" +
            escapeHtml(p.name) +
            "</td>" +
            "<td>" +
            escapeHtml(p.category_name || "—") +
            "</td>" +
            "<td>" +
            escapeHtml(p.unit || "—") +
            "</td>" +
            "<td>" +
            (p.is_active ? "да" : "нет") +
            "</td>" +
            '<td><button type="button" class="btn btn--ghost btn--small" data-edit-product="' +
            p.id +
            '">Изменить</button></td>' +
            "</tr>"
          );
        })
        .join("") || "<tr><td colspan='7'>Пусто</td></tr>";
      bindProductEditButtons(body);
    }
    if (catalogState.viewMode === "cards" && cards) {
      cards.innerHTML = items
        .map(function (p) {
          var media = p.image_path
            ? '<img src="' +
              escapeHtml(p.image_path) +
              '" alt="' +
              escapeHtml(p.image_alt || p.name) +
              '" width="800" height="600" loading="lazy">'
            : '<span class="catalog-status">Нет фото</span>';
          return (
            '<article class="admin-product-card" data-open-product="' +
            p.id +
            '" tabindex="0" role="button" aria-label="Открыть товар ' +
            escapeHtml(p.sku) +
            '">' +
            '<div class="admin-product-card__media">' +
            media +
            "</div>" +
            "<div>" +
            '<div class="admin-product-card__sku">' +
            escapeHtml(p.sku) +
            "</div>" +
            '<h3 class="admin-product-card__title">' +
            escapeHtml(p.name) +
            "</h3>" +
            '<p class="admin-product-card__meta">' +
            escapeHtml(p.category_name || "—") +
            " · " +
            escapeHtml(p.unit || "ед. не задана") +
            " · " +
            (p.is_active ? "активен" : "выключен") +
            "</p>" +
            '<button type="button" class="btn btn--secondary btn--small" data-edit-product="' +
            p.id +
            '">Изменить</button>' +
            "</div></article>"
          );
        })
        .join("") || '<p class="catalog-status">Пусто</p>';
      bindProductEditButtons(cards);
    }
  }

  function renderProductPreview(path) {
    var box = $("product-image-preview");
    if (!box) return;
    if (path) {
      box.innerHTML =
        '<img src="' +
        escapeHtml(path) +
        '" alt="" width="800" height="600" onerror="this.parentNode.innerHTML=\'<span class=&quot;catalog-status&quot;>Фото недоступно</span>\'">';
    } else {
      box.innerHTML = '<span class="catalog-status">Нет фото</span>';
    }
  }

  function resetCategoryForm() {
    $("category-id").value = "";
    $("category-name").value = "";
    $("category-slug").value = "";
    $("category-sort").value = "0";
    $("category-active").checked = true;
    $("admin-category-form-title").textContent = "Новая категория";
    $("admin-category-status").hidden = true;
  }

  function resetProductForm() {
    $("product-id").value = "";
    $("product-sku").value = "";
    $("product-name").value = "";
    $("product-source-name").value = "";
    $("product-description").value = "";
    $("product-unit").value = "";
    $("product-min-qty").value = "";
    $("product-step-qty").value = "";
    $("product-purchase").value = "";
    $("product-sale").value = "";
    $("product-sort").value = "0";
    $("product-active").checked = true;
    $("product-image-alt").value = "";
    $("product-image-status").value = "illustrative";
    $("product-image-file").value = "";
    renderProductPreview(null);
    $("admin-product-form-title").textContent = "Новая позиция";
    $("admin-product-status").hidden = true;
    if (catalogState.categories.length) {
      $("product-category").value = String(catalogState.categories[0].id);
    }
  }

  async function loadCategories() {
    var root = $("admin-category-tags");
    if (root) root.innerHTML = '<span class="catalog-status">Загрузка категорий…</span>';
    try {
      var data = await window.BoyarFreshAPI.admin.listCategories();
      catalogState.categories = data.items || data || [];
      fillCategorySelects();
      renderCategoryTags();
    } catch (err) {
      if (root) root.innerHTML = '<span class="form__error">' + escapeHtml(err.message) + "</span>";
    }
  }

  async function openProduct(id) {
    resetProductForm();
    openModal("admin-product-modal");
    setStatus($("admin-product-status"), true, "Загрузка…");
    try {
      var product = await window.BoyarFreshAPI.admin.getProduct(id);
      $("product-id").value = String(product.id);
      $("product-sku").value = product.sku || "";
      $("product-name").value = product.name || "";
      $("product-source-name").value = product.source_name || "";
      $("product-description").value = product.description || "";
      $("product-category").value = String(product.category_id);
      $("product-unit").value = product.unit || "";
      $("product-min-qty").value = milliToQty(product.min_qty_milli);
      $("product-step-qty").value = milliToQty(product.step_qty_milli);
      $("product-purchase").value =
        product.purchase_price_minor != null ? String(product.purchase_price_minor / 100) : "";
      $("product-sale").value =
        product.sale_price_minor != null ? String(product.sale_price_minor / 100) : "";
      $("product-sort").value = String(product.sort_order || 0);
      $("product-active").checked = Boolean(product.is_active);
      $("product-image-alt").value = product.image_alt || "";
      $("product-image-status").value = product.image_status || "illustrative";
      $("product-image-file").value = "";
      renderProductPreview(product.image_path);
      $("admin-product-form-title").textContent = "Товар · " + product.sku;
      $("admin-product-status").hidden = true;
      $("product-name").focus();
    } catch (err) {
      setStatus($("admin-product-status"), false, err.message);
    }
  }

  function collectProductPayload() {
    var unit = $("product-unit").value || null;
    var minQty = qtyToMilli($("product-min-qty").value);
    var stepQty = qtyToMilli($("product-step-qty").value);
    if (unit && (minQty == null || stepQty == null)) {
      throw new Error("Для единицы укажите минимальное количество и шаг");
    }
    return {
      category_id: Number($("product-category").value),
      sku: $("product-sku").value.trim(),
      name: $("product-name").value.trim(),
      source_name: $("product-source-name").value.trim() || null,
      description: $("product-description").value.trim() || null,
      unit: unit,
      min_qty_milli: unit ? minQty : null,
      step_qty_milli: unit ? stepQty : null,
      purchase_price_minor: rubToMinor($("product-purchase").value),
      sale_price_minor: rubToMinor($("product-sale").value),
      is_active: $("product-active").checked,
      sort_order: Number($("product-sort").value || 0),
      image_alt: $("product-image-alt").value.trim() || null,
      image_status: $("product-image-status").value || "illustrative",
    };
  }

  async function loadProducts() {
    var body = $("admin-products-body");
    var cards = $("admin-products-cards");
    var meta = $("admin-products-meta");
    var pager = $("admin-products-pagination");
    if (body) body.innerHTML = "<tr><td colspan='7'>Загрузка…</td></tr>";
    if (cards) cards.innerHTML = '<p class="catalog-status">Загрузка…</p>';
    try {
      var q = $("admin-product-q").value.trim();
      var category = catalogState.categoryFilter || "";
      var data = await window.BoyarFreshAPI.admin.listProducts({
        q: q || undefined,
        category: category || undefined,
        page: catalogState.productsPage,
        page_size: catalogState.productsPageSize,
      });
      catalogState.products = data.items || [];
      var total = data.total || 0;
      var pages = Math.max(1, Math.ceil(total / catalogState.productsPageSize));
      if (catalogState.productsPage > pages) {
        catalogState.productsPage = pages;
        return loadProducts();
      }
      if (meta) {
        meta.textContent = total
          ? "Показаны " +
            ((catalogState.productsPage - 1) * catalogState.productsPageSize + 1) +
            "–" +
            Math.min(catalogState.productsPage * catalogState.productsPageSize, total) +
            " из " +
            total
          : "Ничего не найдено";
      }
      renderProductsView();
      if (pager) {
        if (pages <= 1) {
          pager.innerHTML = "";
        } else {
          pager.innerHTML =
            '<button type="button" class="btn btn--ghost btn--small" data-prod-prev' +
            (catalogState.productsPage <= 1 ? " disabled" : "") +
            ">Назад</button>" +
            '<span class="catalog-status">Стр. ' +
            catalogState.productsPage +
            " из " +
            pages +
            "</span>" +
            '<button type="button" class="btn btn--ghost btn--small" data-prod-next' +
            (catalogState.productsPage >= pages ? " disabled" : "") +
            ">Вперёд</button>";
          var prev = pager.querySelector("[data-prod-prev]");
          var next = pager.querySelector("[data-prod-next]");
          if (prev) {
            prev.addEventListener("click", function () {
              catalogState.productsPage -= 1;
              loadProducts();
            });
          }
          if (next) {
            next.addEventListener("click", function () {
              catalogState.productsPage += 1;
              loadProducts();
            });
          }
        }
      }
    } catch (err) {
      catalogState.products = [];
      if (body) body.innerHTML = "<tr><td colspan='7'>" + escapeHtml(err.message) + "</td></tr>";
      if (cards) cards.innerHTML = '<p class="form__error">' + escapeHtml(err.message) + "</p>";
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
    var logoutBtn = $("admin-logout-btn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", async function () {
        try {
          await window.BoyarFreshAPI.warmCsrf();
          await window.BoyarFreshAPI.logout();
        } catch (_) {}
        location.href = "/account/";
      });
    }

    showPanel("home");
    loadSummary();
    loadOrders();
    loadPriceRequests();
    loadCategories().then(loadProducts);
    loadCustomers();
    loadSettings();

    $("admin-order-status").addEventListener("change", loadOrders);
    $("admin-product-search").addEventListener("submit", function (event) {
      event.preventDefault();
      catalogState.productsPage = 1;
      loadProducts();
    });

    document.querySelectorAll("[data-view-mode]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        setViewMode(btn.getAttribute("data-view-mode"));
      });
    });
    setViewMode(catalogState.viewMode);

    $("admin-category-new").addEventListener("click", function () {
      resetCategoryForm();
      openModal("admin-category-modal");
      $("category-name").focus();
    });
    $("admin-category-cancel").addEventListener("click", function () {
      closeModal("admin-category-modal");
      resetCategoryForm();
    });
    $("admin-category-modal").addEventListener("click", function (event) {
      if (event.target === $("admin-category-modal")) {
        closeModal("admin-category-modal");
        resetCategoryForm();
      }
    });
    $("admin-category-form").addEventListener("submit", async function (event) {
      event.preventDefault();
      var status = $("admin-category-status");
      var payload = {
        name: $("category-name").value.trim(),
        slug: $("category-slug").value.trim().toLowerCase(),
        sort_order: Number($("category-sort").value || 0),
        is_active: $("category-active").checked,
      };
      try {
        var id = $("category-id").value;
        var saved;
        if (id) {
          saved = await window.BoyarFreshAPI.admin.patchCategory(Number(id), payload);
        } else {
          saved = await window.BoyarFreshAPI.admin.createCategory(payload);
        }
        catalogState.categoryFilter = saved.slug;
        setStatus(status, true, "Сохранено");
        await loadCategories();
        catalogState.productsPage = 1;
        await loadProducts();
        closeModal("admin-category-modal");
        resetCategoryForm();
      } catch (err) {
        setStatus(status, false, err.message);
      }
    });

    $("admin-product-new").addEventListener("click", function () {
      resetProductForm();
      openModal("admin-product-modal");
      $("product-sku").focus();
    });
    $("admin-product-cancel").addEventListener("click", function () {
      closeModal("admin-product-modal");
      resetProductForm();
    });
    $("admin-product-modal").addEventListener("click", function (event) {
      if (event.target === $("admin-product-modal")) {
        closeModal("admin-product-modal");
        resetProductForm();
      }
    });
    $("admin-product-form").addEventListener("submit", async function (event) {
      event.preventDefault();
      var status = $("admin-product-status");
      try {
        var payload = collectProductPayload();
        var id = $("product-id").value;
        var saved;
        if (id) {
          saved = await window.BoyarFreshAPI.admin.patchProduct(Number(id), payload);
        } else {
          var createPayload = Object.assign({}, payload);
          delete createPayload.image_alt;
          delete createPayload.image_status;
          saved = await window.BoyarFreshAPI.admin.createProduct(createPayload);
          if (payload.image_alt || payload.image_status) {
            saved = await window.BoyarFreshAPI.admin.patchProduct(saved.id, {
              image_alt: payload.image_alt,
              image_status: payload.image_status,
            });
          }
        }
        var file = $("product-image-file").files && $("product-image-file").files[0];
        if (file) {
          saved = await window.BoyarFreshAPI.admin.uploadProductImage(saved.id, file);
        }
        setStatus(status, true, "Сохранено · " + saved.sku);
        await loadProducts();
        closeModal("admin-product-modal");
        resetProductForm();
      } catch (err) {
        setStatus(status, false, err.message);
      }
    });

    $("admin-price-search").addEventListener("submit", function (event) {
      event.preventDefault();
      priceState.page = 1;
      loadPriceRequests();
    });
    $("admin-price-state").addEventListener("change", function () {
      priceState.page = 1;
      loadPriceRequests();
    });
    $("admin-price-close").addEventListener("click", function () {
      closeModal("admin-price-modal");
    });
    $("admin-price-modal").addEventListener("click", function (event) {
      if (event.target === $("admin-price-modal")) closeModal("admin-price-modal");
    });

    document.addEventListener("keydown", function (event) {
      if (event.key !== "Escape") return;
      if ($("admin-price-modal").classList.contains("is-open")) {
        closeModal("admin-price-modal");
      } else if ($("admin-product-modal").classList.contains("is-open")) {
        closeModal("admin-product-modal");
        resetProductForm();
      } else if ($("admin-category-modal").classList.contains("is-open")) {
        closeModal("admin-category-modal");
        resetCategoryForm();
      }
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
