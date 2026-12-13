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
  };

  var CATEGORY_IMAGES = {
    vegetables: "/assets/images/categories/vegetables.svg",
    greens: "/assets/images/categories/greens.svg",
    fruit: "/assets/images/categories/fruit.svg",
    exotic: "/assets/images/categories/exotic.svg",
    pickles: "/assets/images/categories/pickles.svg",
    nuts: "/assets/images/categories/nuts.svg",
    dried: "/assets/images/categories/dried.svg",
  };

  function $(id) {
    return document.getElementById(id);
  }

  function qtyFromInput(input, product) {
    var raw = parseFloat(String(input.value).replace(",", "."));
    if (!isFinite(raw) || raw <= 0) raw = (product.min_qty_milli || 1000) / 1000;
    var milli = Math.round(raw * 1000);
    var step = product.step_qty_milli || 1000;
    var min = product.min_qty_milli || step;
    if (milli < min) milli = min;
    milli = Math.round(milli / step) * step;
    if (milli < min) milli = min;
    return milli;
  }

  function productImage(product) {
    if (product.image_path) return product.image_path;
    if (product.category_slug && CATEGORY_IMAGES[product.category_slug]) {
      return CATEGORY_IMAGES[product.category_slug];
    }
    return "/assets/images/categories/vegetables.svg";
  }

  function priceLabel(product) {
    if (state.publicPrices && product.sale_price_minor != null) {
      return (product.sale_price_minor / 100).toLocaleString("ru-RU") + " ₽";
    }
    return "Цена по запросу";
  }

  function unitLabel(product) {
    if (!product.unit) return "Единица уточняется";
    return "Ед.: " + product.unit;
  }

  function renderChips() {
    var root = $("category-chips");
    if (!root) return;
    var html =
      '<button type="button" class="chip' +
      (!state.category ? " is-active" : "") +
      '" data-category="">Все</button>';
    state.categories.forEach(function (cat) {
      html +=
        '<button type="button" class="chip' +
        (state.category === cat.slug ? " is-active" : "") +
        '" data-category="' +
        cat.slug +
        '">' +
        cat.name +
        "</button>";
    });
    root.innerHTML = html;
    root.querySelectorAll(".chip").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.category = btn.getAttribute("data-category") || "";
        state.page = 1;
        renderChips();
        loadProducts();
      });
    });
  }

  function renderProducts(items) {
    var root = $("product-grid");
    var empty = $("catalog-empty");
    if (!root) return;
    if (!items.length) {
      root.innerHTML = "";
      if (empty) empty.hidden = false;
      return;
    }
    if (empty) empty.hidden = true;
    root.innerHTML = items
      .map(function (product) {
        var canOrder = Boolean(product.unit);
        var defaultQty = ((product.min_qty_milli || 1000) / 1000).toString();
        return (
          '<article class="product-card" data-product-id="' +
          product.id +
          '">' +
          '<div class="product-card__media"><img src="' +
          productImage(product) +
          '" alt="' +
          escapeHtml(product.name) +
          '" width="640" height="480" loading="lazy"></div>' +
          '<div class="product-card__body">' +
          '<div class="product-card__sku">' +
          escapeHtml(product.sku) +
          "</div>" +
          '<h2 class="product-card__title">' +
          escapeHtml(product.name) +
          "</h2>" +
          (product.description
            ? '<p class="product-card__meta">' + escapeHtml(product.description) + "</p>"
            : "") +
          '<p class="product-card__meta">' +
          unitLabel(product) +
          "</p>" +
          '<p class="product-card__price">' +
          priceLabel(product) +
          "</p>" +
          (canOrder
            ? '<div class="product-card__actions">' +
              '<div class="qty-input" data-qty>' +
              '<button type="button" data-qty-dec aria-label="Уменьшить">−</button>' +
              '<input type="number" min="0.001" step="0.001" value="' +
              defaultQty +
              '" aria-label="Количество">' +
              '<button type="button" data-qty-inc aria-label="Увеличить">+</button>' +
              "</div>" +
              '<button type="button" class="btn btn--primary btn--small" data-add>Добавить</button>' +
              "</div>"
            : '<p class="alert alert--info">Позиция доступна для просмотра. Количество можно будет заказать после подтверждения единицы измерения.</p>') +
          "</div></article>"
        );
      })
      .join("");

    root.querySelectorAll(".product-card").forEach(function (card) {
      var product = items.find(function (item) {
        return String(item.id) === card.getAttribute("data-product-id");
      });
      if (!product || !product.unit) return;
      var qtyBox = card.querySelector("[data-qty]");
      var input = qtyBox.querySelector("input");
      var step = (product.step_qty_milli || 1000) / 1000;

      qtyBox.querySelector("[data-qty-dec]").addEventListener("click", function () {
        var current = parseFloat(input.value) || step;
        input.value = String(Math.max(step, Math.round((current - step) * 1000) / 1000));
      });
      qtyBox.querySelector("[data-qty-inc]").addEventListener("click", function () {
        var current = parseFloat(input.value) || 0;
        input.value = String(Math.round((current + step) * 1000) / 1000);
      });
      card.querySelector("[data-add]").addEventListener("click", function () {
        var milli = qtyFromInput(input, product);
        window.BoyarFreshCart.upsert(product, milli);
        if (window.BoyarFresh) window.BoyarFresh.trackEvent("add_to_draft");
        var btn = card.querySelector("[data-add]");
        var prev = btn.textContent;
        btn.textContent = "Добавлено";
        setTimeout(function () {
          btn.textContent = prev;
        }, 1200);
      });
    });
  }

  function renderPagination() {
    var root = $("catalog-pagination");
    if (!root) return;
    var pages = Math.max(1, Math.ceil(state.total / state.pageSize));
    if (pages <= 1) {
      root.innerHTML = "";
      return;
    }
    root.innerHTML =
      '<button type="button" class="btn btn--ghost btn--small" data-page-prev' +
      (state.page <= 1 ? " disabled" : "") +
      ">Назад</button>" +
      '<span class="catalog-status">Стр. ' +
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
        loadProducts();
      });
    }
    if (next) {
      next.addEventListener("click", function () {
        state.page += 1;
        loadProducts();
      });
    }
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function loadProducts() {
    var status = $("catalog-status");
    if (status) status.textContent = "Загрузка…";
    try {
      var data = await window.BoyarFreshAPI.getProducts({
        q: state.q,
        category: state.category || undefined,
        page: state.page,
        page_size: state.pageSize,
      });
      state.total = data.total || (data.items ? data.items.length : 0);
      var items = (data.items || []).map(function (item) {
        if (!item.category_slug && item.category && item.category.slug) {
          item.category_slug = item.category.slug;
        }
        return item;
      });
      renderProducts(items);
      renderPagination();
      if (status) {
        status.textContent = state.total
          ? "Найдено позиций: " + state.total
          : "Ничего не найдено";
      }
    } catch (err) {
      if (status) status.textContent = err.message || "Не удалось загрузить каталог";
      renderProducts([]);
    }
  }

  async function init() {
    if (!$("product-grid") || !window.BoyarFreshAPI) return;
    var params = new URLSearchParams(window.location.search);
    state.category = params.get("category") || "";
    state.q = params.get("q") || "";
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
    renderChips();

    if (search) {
      var timer = null;
      search.addEventListener("input", function () {
        clearTimeout(timer);
        timer = setTimeout(function () {
          state.q = search.value.trim();
          state.page = 1;
          loadProducts();
        }, 250);
      });
    }

    var clearBtn = $("catalog-clear");
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        state.q = "";
        state.category = "";
        state.page = 1;
        if (search) search.value = "";
        renderChips();
        loadProducts();
      });
    }

    loadProducts();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
