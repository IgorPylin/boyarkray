(function (global) {
  "use strict";

  var STORAGE_KEY = "boyar_fresh_draft_v1";

  function read() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return { items: [] };
      var data = JSON.parse(raw);
      if (!data || !Array.isArray(data.items)) return { items: [] };
      return { items: data.items };
    } catch (_) {
      return { items: [] };
    }
  }

  function write(draft) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ items: draft.items || [] }));
    notify();
  }

  function notify() {
    var count = getCount();
    document.querySelectorAll("[data-cart-count]").forEach(function (el) {
      el.textContent = String(count);
      el.hidden = count === 0;
    });
    document.dispatchEvent(new CustomEvent("boyar:cart-changed", { detail: { count: count } }));
  }

  function getItems() {
    return read().items.slice();
  }

  function getCount() {
    return read().items.reduce(function (sum, item) {
      return sum + 1;
    }, 0);
  }

  function findIndex(items, productId) {
    for (var i = 0; i < items.length; i++) {
      if (Number(items[i].product_id) === Number(productId)) return i;
    }
    return -1;
  }

  function upsert(product, quantityMilli, options) {
    options = options || {};
    var draft = read();
    var idx = findIndex(draft.items, product.id);
    var entry = {
      product_id: product.id,
      sku: product.sku,
      name: product.name,
      unit: product.unit || null,
      quantity_milli: quantityMilli,
      min_qty_milli: product.min_qty_milli || 1000,
      step_qty_milli: product.step_qty_milli || 1000,
      image_path: product.image_path || null,
    };
    if (idx >= 0) {
      if (options.replace) {
        draft.items[idx] = entry;
      } else {
        draft.items[idx].quantity_milli =
          Number(draft.items[idx].quantity_milli || 0) + Number(quantityMilli || 0);
        draft.items[idx].unit = entry.unit;
        draft.items[idx].name = entry.name;
        draft.items[idx].image_path = entry.image_path;
      }
      entry = draft.items[idx];
    } else {
      draft.items.push(entry);
    }
    write(draft);
    return entry;
  }

  function add(product, quantityMilli) {
    return upsert(product, quantityMilli, { replace: false });
  }

  function setQuantity(productId, quantityMilli) {
    var draft = read();
    var idx = findIndex(draft.items, productId);
    if (idx < 0) return;
    if (quantityMilli <= 0) {
      draft.items.splice(idx, 1);
    } else {
      draft.items[idx].quantity_milli = quantityMilli;
    }
    write(draft);
  }

  function remove(productId) {
    setQuantity(productId, 0);
  }

  function clear() {
    write({ items: [] });
  }

  function toOrderItems() {
    return getItems().map(function (item) {
      return {
        product_id: item.product_id,
        quantity_milli: item.quantity_milli,
      };
    });
  }

  function formatQty(milli, unit) {
    var value = (Number(milli) || 0) / 1000;
    var text = Number.isInteger(value) ? String(value) : String(Math.round(value * 1000) / 1000);
    return unit ? text + " " + unit : text;
  }

  global.BoyarFreshCart = {
    getItems: getItems,
    getCount: getCount,
    upsert: upsert,
    add: add,
    setQuantity: setQuantity,
    remove: remove,
    clear: clear,
    toOrderItems: toOrderItems,
    formatQty: formatQty,
    refreshBadges: notify,
  };

  document.addEventListener("DOMContentLoaded", notify);
})(window);
