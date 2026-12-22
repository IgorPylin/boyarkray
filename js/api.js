(function (global) {
  "use strict";

  var API_BASE = "/api/v1";
  var CSRF_COOKIE = "csrf";

  function getCookie(name) {
    var match = document.cookie.match(new RegExp("(?:^|; )" + name.replace(/([.$?*|{}()[\]\\/+^])/g, "\\$1") + "=([^;]*)"));
    return match ? decodeURIComponent(match[1]) : "";
  }

  function ensureCsrf() {
    return getCookie(CSRF_COOKIE);
  }

  function toQuery(params) {
    var q = new URLSearchParams();
    Object.keys(params || {}).forEach(function (key) {
      if (params[key] !== undefined && params[key] !== null && params[key] !== "") {
        q.set(key, params[key]);
      }
    });
    return q.toString();
  }

  async function warmCsrf() {
    if (!ensureCsrf()) {
      try {
        await fetch(API_BASE + "/settings/public", { credentials: "include" });
      } catch (_) {
        /* API may be offline during static preview */
      }
    }
    return ensureCsrf();
  }

  async function request(path, options) {
    options = options || {};
    var method = (options.method || "GET").toUpperCase();
    var headers = Object.assign({}, options.headers || {});
    if (options.json !== undefined) {
      headers["Content-Type"] = "application/json";
    }
    if (method !== "GET" && method !== "HEAD") {
      var csrf = ensureCsrf() || (await warmCsrf());
      if (csrf) headers["X-CSRF-Token"] = csrf;
    }
    var response = await fetch(API_BASE + path, {
      method: method,
      credentials: "include",
      headers: headers,
      body: options.json !== undefined ? JSON.stringify(options.json) : options.body,
    });
    var data = null;
    var text = await response.text();
    if (text) {
      try {
        data = JSON.parse(text);
      } catch (_) {
        data = { detail: text };
      }
    }
    if (!response.ok) {
      var err = new Error(formatError(data) || "Ошибка запроса");
      err.status = response.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function formatError(data) {
    if (!data) return "";
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail
        .map(function (item) {
          if (typeof item === "string") return item;
          return item.msg || JSON.stringify(item);
        })
        .join("; ");
    }
    return data.message || "";
  }

  var api = {
    warmCsrf: warmCsrf,
    getSettings: function () {
      return request("/settings/public");
    },
    getCategories: function () {
      return request("/categories");
    },
    getProducts: function (params) {
      var q = new URLSearchParams();
      Object.keys(params || {}).forEach(function (key) {
        if (params[key] !== undefined && params[key] !== null && params[key] !== "") {
          q.set(key, params[key]);
        }
      });
      var qs = q.toString();
      return request("/products" + (qs ? "?" + qs : ""));
    },
    getProduct: function (id) {
      return request("/products/" + id);
    },
    createPriceRequest: function (payload) {
      return request("/price-requests", { method: "POST", json: payload });
    },
    register: function (payload) {
      return request("/auth/register", { method: "POST", json: payload });
    },
    login: function (payload) {
      return request("/auth/login", { method: "POST", json: payload });
    },
    forgotPassword: function (payload) {
      return request("/auth/forgot-password", { method: "POST", json: payload });
    },
    resetPassword: function (payload) {
      return request("/auth/reset-password", { method: "POST", json: payload });
    },
    logout: function () {
      return request("/auth/logout", { method: "POST", json: {} });
    },
    me: function () {
      return request("/auth/me");
    },
    updateMe: function (payload) {
      return request("/me", { method: "PATCH", json: payload });
    },
    estimateOrder: function (payload) {
      return request("/orders/estimate", { method: "POST", json: payload });
    },
    createOrder: function (payload, idempotencyKey) {
      return request("/orders", {
        method: "POST",
        json: payload,
        headers: { "Idempotency-Key": idempotencyKey },
      });
    },
    listOrders: function (params) {
      var q = toQuery(params);
      return request("/orders" + (q ? "?" + q : ""));
    },
    getOrder: function (id) {
      return request("/orders/" + id);
    },
    listRecurring: function () {
      return request("/recurring-orders");
    },
    patchRecurring: function (id, payload) {
      return request("/recurring-orders/" + id, { method: "PATCH", json: payload });
    },
    admin: {
      summary: function () {
        return request("/admin/summary");
      },
      dashboard: function () {
        return request("/admin/orders?status=new&page_size=10");
      },
      listOrders: function (params) {
        var q = toQuery(params);
        return request("/admin/orders" + (q ? "?" + q : ""));
      },
      getOrder: function (id) {
        return request("/admin/orders/" + id);
      },
      patchOrder: function (id, payload) {
        return request("/admin/orders/" + id, { method: "PATCH", json: payload });
      },
      setStatus: function (id, payload) {
        return request("/admin/orders/" + id + "/status", { method: "POST", json: payload });
      },
      createQuote: function (id, payload) {
        return request("/admin/orders/" + id + "/quotes", { method: "POST", json: payload });
      },
      sendQuote: function (orderId, quoteId, payload) {
        return request("/admin/orders/" + orderId + "/quotes/" + quoteId + "/send", {
          method: "POST",
          json: payload || {},
        });
      },
      acceptQuote: function (orderId, quoteId, payload) {
        return request("/admin/orders/" + orderId + "/quotes/" + quoteId + "/accept", {
          method: "POST",
          json: payload || {},
        });
      },
      listCustomers: function (params) {
        var q = toQuery(params);
        return request("/admin/customers" + (q ? "?" + q : ""));
      },
      listProducts: function (params) {
        var q = new URLSearchParams();
        Object.keys(params || {}).forEach(function (key) {
          if (params[key] !== undefined && params[key] !== null && params[key] !== "") {
            q.set(key, params[key]);
          }
        });
        var qs = q.toString();
        return request("/admin/products" + (qs ? "?" + qs : ""));
      },
      getProduct: function (id) {
        return request("/admin/products/" + id);
      },
      createProduct: function (payload) {
        return request("/admin/products", { method: "POST", json: payload });
      },
      patchProduct: function (id, payload) {
        return request("/admin/products/" + id, { method: "PATCH", json: payload });
      },
      uploadProductImage: function (id, file) {
        var body = new FormData();
        body.append("file", file);
        return request("/admin/products/" + id + "/image", { method: "POST", body: body });
      },
      listCategories: function () {
        return request("/admin/categories");
      },
      createCategory: function (payload) {
        return request("/admin/categories", { method: "POST", json: payload });
      },
      patchCategory: function (id, payload) {
        return request("/admin/categories/" + id, { method: "PATCH", json: payload });
      },
      listPriceRequests: function (params) {
        var q = new URLSearchParams();
        Object.keys(params || {}).forEach(function (key) {
          if (params[key] !== undefined && params[key] !== null && params[key] !== "") {
            q.set(key, params[key]);
          }
        });
        var qs = q.toString();
        return request("/admin/price-requests" + (qs ? "?" + qs : ""));
      },
      getPriceRequest: function (id) {
        return request("/admin/price-requests/" + id);
      },
      patchPriceRequest: function (id, payload) {
        return request("/admin/price-requests/" + id, { method: "PATCH", json: payload });
      },
      getSettings: function () {
        return request("/admin/settings");
      },
      patchSettings: function (payload) {
        return request("/admin/settings", { method: "PATCH", json: payload });
      },
      listRecurring: function () {
        return request("/admin/recurring-orders");
      },
      patchRecurring: function (id, payload) {
        return request("/admin/recurring-orders/" + id, { method: "PATCH", json: payload });
      },
    },
  };

  global.BoyarFreshAPI = api;
})(window);
