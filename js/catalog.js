(function () {
  "use strict";

  var state = {
    categories: [],
    category: "",
    q: "",
    page: 1,
    pageSize: 24,
    total: 0,
    publicPrices: false,
    requestId: 0,
    items: [],
    detailProduct: null,
  };

  var PLACEHOLDER_LABEL = "Фото уточняется";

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

  function skuImagePath(sku) {
    if (!sku) return null;
    return "/assets/images/catalog/" + String(sku).toLowerCase() + ".webp";
  }

  function productImage(product) {
    if (product.image_path) return product.image_path;
    return skuImagePath(product.sku) || "/assets/images/categories/vegetables.webp";
  }

  function productAlt(product) {
    if (product.image_status === "placeholder") {
      return PLACEHOLDER_LABEL + ": " + (product.name || product.sku);
    }
    return product.image_alt || product.name || product.sku;
  }

  function priceLabel(product) {
    if (state.publicPrices && product.sale_price_minor != null) {
      return (product.sale_price_minor / 100).toLocaleString("ru-RU") + " ₽";
    }
    return "Цена по запросу";
  }

  function unitLabel(product) {
    if (!product.unit) return "Единица уточняется";
    return product.unit;
  }

  function qtyStep(product) {
    return (product.step_qty_milli || 1000) / 1000;
  }

  function qtyMin(product) {
    return (product.min_qty_milli || product.step_qty_milli || 1000) / 1000;
  }

  function normalizeQty(raw, product) {
    var step = qtyStep(product);
    var min = qtyMin(product);
    var value = parseFloat(String(raw).replace(",", "."));
    if (!isFinite(value) || value <= 0) {
      return { ok: false, value: min, message: "Укажите количество больше нуля" };
    }
    var milli = Math.round(value * 1000);
    var stepMilli = Math.round(step * 1000);
    if (milli % stepMilli !== 0) {
      milli = Math.round(milli / stepMilli) * stepMilli;
    }
    if (milli < Math.round(min * 1000)) {
      return { ok: false, value: min, message: "Минимум: " + min + " " + unitLabel(product) };
    }
    return { ok: true, value: milli / 1000, milli: milli, message: "" };
  }

  function syncUrl() {
    var params = new URLSearchParams();
    if (state.category) params.set("category", state.category);
    if (state.q) params.set("q", state.q);
    if (state.page > 1) params.set("page", String(state.page));
    var qs = params.toString();
    var next = window.location.pathname + (qs ? "?" + qs : "");
    if (next !== window.location.pathname + window.location.search) {
      history.pushState({ catalog: true }, "", next);
    }
  }

  function readUrlState() {
    var params = new URLSearchParams(window.location.search);
    state.category = params.get("category") || "";
    state.q = (params.get("q") || "").trim();
    var page = parseInt(params.get("page") || "1", 10);
    state.page = isFinite(page) && page > 0 ? page : 1;
  }

  function renderFilters() {
    var chips = $("category-chips");
    var select = $("category-select");
    if (chips) {
      var html =
        '<button type="button" class="chip' +
        (!state.category ? " is-active" : "") +
        '" data-category="" aria-pressed="' +
        (!state.category ? "true" : "false") +
        '">Все</button>';
      state.categories.forEach(function (cat) {
        var active = state.category === cat.slug;
        html +=
          '<button type="button" class="chip' +
          (active ? " is-active" : "") +
          '" data-category="' +
          escapeHtml(cat.slug) +
          '" aria-pressed="' +
          (active ? "true" : "false") +
          '">' +
          escapeHtml(cat.name) +
          "</button>";
      });
      chips.innerHTML = html;
      chips.querySelectorAll(".chip").forEach(function (btn) {
        btn.addEventListener("click", function () {
          state.category = btn.getAttribute("data-category") || "";
          state.page = 1;
          renderFilters();
          syncUrl();
          loadProducts();
        });
      });
    }
    if (select) {
      var options =
        '<option value="">Все категории</option>' +
        state.categories
          .map(function (cat) {
            return (
              '<option value="' +
              escapeHtml(cat.slug) +
              '"' +
              (state.category === cat.slug ? " selected" : "") +
              ">" +
              escapeHtml(cat.name) +
              "</option>"
            );
          })
          .join("");
      select.innerHTML = options;
    }
  }

  function closeProductDetail() {
    var modal = $("product-detail-modal");
    if (!modal) return;
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
    document.documentElement.style.overflow = "";
    document.body.style.overflow = "";
    state.detailProduct = null;
  }

  function bindDetailQty(root, product) {
    if (!product.unit) return;
    var qtyBox = root.querySelector("[data-detail-qty]");
    var input = qtyBox && qtyBox.querySelector("input");
    var error = root.querySelector("[data-detail-error]");
    var live = root.querySelector("[data-detail-live]");
    var addBtn = root.querySelector("[data-detail-add]");
    if (!qtyBox || !input || !addBtn) return;
    var step = qtyStep(product);

    qtyBox.querySelector("[data-qty-dec]").addEventListener("click", function () {
      var next = Math.max(qtyMin(product), Math.round(((parseFloat(input.value) || step) - step) * 1000) / 1000);
      input.value = String(next);
      if (error) error.hidden = true;
    });
    qtyBox.querySelector("[data-qty-inc]").addEventListener("click", function () {
      var next = Math.round(((parseFloat(input.value) || 0) + step) * 1000) / 1000;
      input.value = String(next);
      if (error) error.hidden = true;
    });
    addBtn.addEventListener("click", function () {
      var parsed = normalizeQty(input.value, product);
      if (!parsed.ok) {
        if (error) {
          error.hidden = false;
          error.textContent = parsed.message;
        }
        input.value = String(parsed.value);
        return;
      }
      if (error) error.hidden = true;
      input.value = String(parsed.value);
      window.BoyarFreshCart.add(product, parsed.milli);
      if (live) {
        live.textContent =
          "Добавлено: " + product.name + ", " + parsed.value + " " + unitLabel(product);
      }
      var prev = addBtn.textContent;
      addBtn.textContent = "Добавлено";
      setTimeout(function () {
        addBtn.textContent = prev;
      }, 1200);
      if (window.BoyarFresh) window.BoyarFresh.trackEvent("add_to_draft");
    });
  }

  function productDescription(product) {
    var desc = (product.description || "").trim();
    if (desc) return desc;
    var parts = [product.name];
    if (product.category_name) parts.push("категория «" + product.category_name + "»");
    if (product.unit) parts.push("заказ в единицах: " + product.unit);
    parts.push("цену уточним в коммерческом предложении");
    return parts.join(" · ") + ".";
  }

  function renderProductDetail(product) {
    var root = $("product-detail-root");
    if (!root || !product) return;
    var canOrder = Boolean(product.unit);
    var step = qtyStep(product);
    var min = qtyMin(product);
    var desc = productDescription(product);
    var statusBadge =
      product.image_status === "placeholder"
        ? '<span class="product-card__badge">' + PLACEHOLDER_LABEL + "</span>"
        : product.image_status === "requires_supplier_review"
          ? '<span class="product-card__badge product-card__badge--note">Иллюстрация уточняется</span>'
          : "";

    root.innerHTML =
      '<div class="product-detail__media">' +
      statusBadge +
      '<img src="' +
      escapeHtml(productImage(product)) +
      '" alt="' +
      escapeHtml(productAlt(product)) +
      '" width="1000" height="1000" ' +
      'onerror="this.onerror=null;this.removeAttribute(\'src\');this.parentNode.classList.add(\'is-missing\');">' +
      "</div>" +
      '<div class="product-detail__body">' +
      '<div class="product-detail__sku">' +
      escapeHtml(product.sku) +
      "</div>" +
      '<h2 class="product-detail__title" id="product-detail-title">' +
      escapeHtml(product.name) +
      "</h2>" +
      '<div class="product-detail__meta">' +
      (product.category_name
        ? '<span class="product-detail__chip">' + escapeHtml(product.category_name) + "</span>"
        : "") +
      '<span class="product-detail__chip">Ед.: ' +
      escapeHtml(unitLabel(product)) +
      "</span>" +
      "</div>" +
      '<p class="product-detail__desc">' +
      escapeHtml(desc) +
      "</p>" +
      '<p class="product-detail__price">' +
      priceLabel(product) +
      "</p>" +
      (canOrder
        ? '<div class="product-detail__actions">' +
          '<div class="product-detail__order-row">' +
          '<label class="product-detail__qty">' +
          '<span class="product-detail__qty-label">Количество</span>' +
          '<div class="qty-input" data-detail-qty>' +
          '<button type="button" data-qty-dec aria-label="Уменьшить количество">−</button>' +
          '<input type="number" min="' +
          min +
          '" step="' +
          step +
          '" value="' +
          min +
          '" aria-label="Количество, ' +
          escapeHtml(unitLabel(product)) +
          '">' +
          '<button type="button" data-qty-inc aria-label="Увеличить количество">+</button>' +
          "</div></label>" +
          '<button type="button" class="btn btn--primary product-detail__add" data-detail-add>В заявку</button>' +
          "</div>" +
          '<p class="product-detail__hint">Минимум ' +
          min +
          " " +
          escapeHtml(unitLabel(product)) +
          ", шаг " +
          step +
          "</p>" +
          '<p class="form__error product-detail__error" data-detail-error hidden></p>' +
          '<p class="sr-only" data-detail-live aria-live="polite"></p>' +
          "</div>"
        : '<p class="alert alert--info">Количество станет доступно после подтверждения единицы.</p>') +
      "</div>";

    bindDetailQty(root, product);
  }

  async function openProductDetail(productOrId) {
    var modal = $("product-detail-modal");
    var root = $("product-detail-root");
    if (!modal || !root) return;
    var product =
      typeof productOrId === "object" && productOrId
        ? productOrId
        : state.items.find(function (item) {
            return String(item.id) === String(productOrId);
          });

    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    document.documentElement.style.overflow = "hidden";
    document.body.style.overflow = "hidden";
    root.innerHTML = '<p class="catalog-status" style="padding:2rem">Загрузка…</p>';

    try {
      var id = product ? product.id : productOrId;
      if (product) {
        renderProductDetail(product);
      }
      var fresh = await window.BoyarFreshAPI.getProduct(id);
      state.detailProduct = fresh;
      renderProductDetail(fresh);
      var closeBtn = modal.querySelector("[data-close-product-detail]");
      if (closeBtn) closeBtn.focus();
      if (window.BoyarFresh) window.BoyarFresh.trackEvent("open_product_card");
    } catch (err) {
      if (product) {
        state.detailProduct = product;
        renderProductDetail(product);
      } else {
        root.innerHTML =
          '<p class="form__error" style="padding:2rem">' +
          escapeHtml(err.message || "Не удалось открыть товар") +
          "</p>";
      }
    }
  }

  function initProductDetailModal() {
    var modal = $("product-detail-modal");
    if (!modal) return;
    modal.querySelectorAll("[data-close-product-detail]").forEach(function (btn) {
      btn.addEventListener("click", closeProductDetail);
    });
    modal.addEventListener("click", function (event) {
      if (event.target === modal) closeProductDetail();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && modal.classList.contains("is-open")) {
        closeProductDetail();
      }
    });
  }

  function renderProducts(items) {
    var root = $("product-grid");
    var empty = $("catalog-empty");
    if (!root) return;
    state.items = items || [];
    if (!items.length) {
      root.innerHTML = "";
      if (empty) empty.hidden = false;
      return;
    }
    if (empty) empty.hidden = true;

    root.innerHTML = items
      .map(function (product, index) {
        var canOrder = Boolean(product.unit);
        var step = qtyStep(product);
        var min = qtyMin(product);
        var eager = index < 4;
        var statusBadge =
          product.image_status === "placeholder"
            ? '<span class="product-card__badge">' + PLACEHOLDER_LABEL + "</span>"
            : product.image_status === "requires_supplier_review"
              ? '<span class="product-card__badge product-card__badge--note">Иллюстрация уточняется</span>'
              : "";
        return (
          '<article class="product-card" data-product-id="' +
          product.id +
          '">' +
          '<div class="product-card__media" data-open-product role="button" tabindex="0" aria-label="Открыть карточку: ' +
          escapeHtml(product.name) +
          '">' +
          statusBadge +
          '<img src="' +
          escapeHtml(productImage(product)) +
          '" alt="' +
          escapeHtml(productAlt(product)) +
          '" width="800" height="600" ' +
          (eager ? 'fetchpriority="high"' : 'loading="lazy"') +
          ' onerror="this.onerror=null;this.removeAttribute(\'src\');this.alt=\'' +
          PLACEHOLDER_LABEL +
          "';this.parentNode.classList.add('is-missing');\"" +
          ">" +
          "</div>" +
          '<div class="product-card__body">' +
          '<div class="product-card__sku">' +
          escapeHtml(product.sku) +
          "</div>" +
          '<h2 class="product-card__title" data-open-product>' +
          escapeHtml(product.name) +
          "</h2>" +
          '<p class="product-card__meta">Ед.: ' +
          escapeHtml(unitLabel(product)) +
          "</p>" +
          '<p class="product-card__price">' +
          priceLabel(product) +
          "</p>" +
          (canOrder
            ? '<div class="product-card__actions">' +
              '<div class="qty-input" data-qty>' +
              '<button type="button" data-qty-dec aria-label="Уменьшить количество, ' +
              escapeHtml(product.name) +
              '">−</button>' +
              '<input type="number" min="' +
              min +
              '" step="' +
              step +
              '" value="' +
              min +
              '" aria-label="Количество, ' +
              escapeHtml(product.name) +
              ", " +
              escapeHtml(unitLabel(product)) +
              '">' +
              '<button type="button" data-qty-inc aria-label="Увеличить количество, ' +
              escapeHtml(product.name) +
              '">+</button>' +
              "</div>" +
              '<button type="button" class="btn btn--primary btn--small" data-add>Добавить</button>' +
              '<p class="product-card__qty-unit" aria-hidden="true">' +
              escapeHtml(unitLabel(product)) +
              "</p>" +
              '<p class="form__error product-card__error" hidden></p>' +
              '<p class="sr-only" data-live aria-live="polite"></p>' +
              "</div>"
            : '<p class="alert alert--info">Количество станет доступно после подтверждения единицы.</p>') +
          "</div></article>"
        );
      })
      .join("");

    root.querySelectorAll(".product-card").forEach(function (card) {
      var product = items.find(function (item) {
        return String(item.id) === card.getAttribute("data-product-id");
      });
      if (!product) return;

      card.querySelectorAll("[data-open-product]").forEach(function (el) {
        el.addEventListener("click", function () {
          openProductDetail(product);
        });
        el.addEventListener("keydown", function (event) {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            openProductDetail(product);
          }
        });
      });

      if (!product.unit) return;
      var qtyBox = card.querySelector("[data-qty]");
      var input = qtyBox.querySelector("input");
      var error = card.querySelector(".product-card__error");
      var live = card.querySelector("[data-live]");
      var step = qtyStep(product);

      qtyBox.querySelector("[data-qty-dec]").addEventListener("click", function () {
        var next = Math.max(qtyMin(product), Math.round(((parseFloat(input.value) || step) - step) * 1000) / 1000);
        input.value = String(next);
        if (error) error.hidden = true;
      });
      qtyBox.querySelector("[data-qty-inc]").addEventListener("click", function () {
        var next = Math.round(((parseFloat(input.value) || 0) + step) * 1000) / 1000;
        input.value = String(next);
        if (error) error.hidden = true;
      });
      card.querySelector("[data-add]").addEventListener("click", function () {
        var parsed = normalizeQty(input.value, product);
        if (!parsed.ok) {
          if (error) {
            error.hidden = false;
            error.textContent = parsed.message;
          }
          input.value = String(parsed.value);
          return;
        }
        if (error) error.hidden = true;
        input.value = String(parsed.value);
        window.BoyarFreshCart.add(product, parsed.milli);
        if (live) {
          live.textContent =
            "Добавлено: " + product.name + ", " + parsed.value + " " + unitLabel(product);
        }
        var btn = card.querySelector("[data-add]");
        var prev = btn.textContent;
        btn.textContent = "Добавлено";
        setTimeout(function () {
          btn.textContent = prev;
        }, 1200);
        if (window.BoyarFresh) window.BoyarFresh.trackEvent("add_to_draft");
      });
    });
  }

  function renderPagination() {
    var root = $("catalog-pagination");
    if (!root) return;
    var pages = Math.max(1, Math.ceil(state.total / state.pageSize));
    if (state.page > pages) state.page = pages;
    if (pages <= 1) {
      root.innerHTML = "";
      return;
    }
    root.innerHTML =
      '<button type="button" class="btn btn--ghost btn--small" data-page-prev' +
      (state.page <= 1 ? " disabled" : "") +
      ">Назад</button>" +
      '<span class="catalog-status" id="catalog-page-label">Стр. ' +
      state.page +
      " из " +
      pages +
      "</span>" +
      '<button type="button" class="btn btn--ghost btn--small" data-page-next' +
      (state.page >= pages ? " disabled" : "") +
      ">Вперёд</button>";
    var prev = root.querySelector("[data-page-prev]");
    var next = root.querySelector("[data-page-next]");
    if (prev) {
      prev.addEventListener("click", function () {
        state.page -= 1;
        syncUrl();
        loadProducts({ scroll: true });
      });
    }
    if (next) {
      next.addEventListener("click", function () {
        state.page += 1;
        syncUrl();
        loadProducts({ scroll: true });
      });
    }
  }

  function scrollToResults() {
    var target = $("catalog-results") || $("product-grid");
    if (!target) return;
    var top = target.getBoundingClientRect().top + window.scrollY - 80;
    window.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
    var heading = $("catalog-results-title");
    if (heading) heading.focus({ preventScroll: true });
  }

  async function loadProducts(options) {
    options = options || {};
    var status = $("catalog-status");
    var requestId = ++state.requestId;
    if (status) status.textContent = "Загрузка…";
    try {
      var data = await window.BoyarFreshAPI.getProducts({
        q: state.q || undefined,
        category: state.category || undefined,
        page: state.page,
        page_size: state.pageSize,
      });
      if (requestId !== state.requestId) return;
      state.total = data.total || 0;
      var pages = Math.max(1, Math.ceil(state.total / state.pageSize) || 1);
      if (state.page > pages) {
        state.page = pages;
        syncUrl();
        return loadProducts(options);
      }
      var items = data.items || [];
      renderProducts(items);
      renderPagination();
      if (status) {
        if (!state.total) status.textContent = "Ничего не найдено";
        else {
          var from = (state.page - 1) * state.pageSize + 1;
          var to = Math.min(state.page * state.pageSize, state.total);
          status.textContent = "Показаны " + from + "–" + to + " из " + state.total;
        }
      }
      if (options.scroll) scrollToResults();
    } catch (err) {
      if (requestId !== state.requestId) return;
      if (status) status.textContent = err.message || "Не удалось загрузить каталог";
      renderProducts([]);
      var retry = $("catalog-retry");
      if (retry) retry.hidden = false;
    }
  }

  async function init() {
    if (!$("product-grid") || !window.BoyarFreshAPI) return;
    initProductDetailModal();
    readUrlState();
    var search = $("catalog-search");
    if (search) search.value = state.q;

    try {
      var settings = await window.BoyarFreshAPI.getSettings();
      state.publicPrices = Boolean(settings.public_prices_enabled);
    } catch (_) {}

    try {
      var cats = await window.BoyarFreshAPI.getCategories();
      state.categories = Array.isArray(cats) ? cats : cats.items || [];
    } catch (_) {
      state.categories = [];
    }

    // drop invalid category silently
    if (
      state.category &&
      !state.categories.some(function (cat) {
        return cat.slug === state.category;
      })
    ) {
      state.category = "";
      state.page = 1;
      syncUrl();
    }

    renderFilters();

    if (search) {
      var timer = null;
      search.addEventListener("input", function () {
        clearTimeout(timer);
        timer = setTimeout(function () {
          state.q = search.value.trim();
          state.page = 1;
          syncUrl();
          loadProducts();
        }, 250);
      });
    }

    var select = $("category-select");
    if (select) {
      select.addEventListener("change", function () {
        state.category = select.value || "";
        state.page = 1;
        renderFilters();
        syncUrl();
        loadProducts();
      });
    }

    var clearBtn = $("catalog-clear");
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        state.q = "";
        state.category = "";
        state.page = 1;
        if (search) search.value = "";
        renderFilters();
        syncUrl();
        loadProducts();
      });
    }

    var retry = $("catalog-retry");
    if (retry) {
      retry.addEventListener("click", function () {
        retry.hidden = true;
        loadProducts();
      });
    }

    var emptyReset = $("catalog-empty-reset");
    if (emptyReset) {
      emptyReset.addEventListener("click", function () {
        if (clearBtn) clearBtn.click();
      });
    }

    window.addEventListener("popstate", function () {
      readUrlState();
      if (search) search.value = state.q;
      renderFilters();
      loadProducts();
    });

    loadProducts();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
