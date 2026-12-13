(function () {
  "use strict";

  var YANDEX_METRIKA_ID = null;

  function trackEvent(eventName) {
    if (typeof ym === "function" && YANDEX_METRIKA_ID) {
      ym(YANDEX_METRIKA_ID, "reachGoal", eventName);
    }
    if (typeof gtag === "function") {
      gtag("event", eventName);
    }
  }

  function initMobileMenu() {
    var menuBtn = document.getElementById("menu-btn");
    var mobileNav = document.getElementById("mobile-nav");
    if (!menuBtn || !mobileNav) return;

    menuBtn.addEventListener("click", function () {
      var isOpen = mobileNav.classList.toggle("is-open");
      menuBtn.setAttribute("aria-expanded", String(isOpen));
    });

    mobileNav.querySelectorAll("a, button[data-close-menu]").forEach(function (el) {
      el.addEventListener("click", function () {
        mobileNav.classList.remove("is-open");
        menuBtn.setAttribute("aria-expanded", "false");
      });
    });
  }

  function initHeaderShadow() {
    var header = document.getElementById("header");
    if (!header) return;
    var onScroll = function () {
      header.classList.toggle("is-scrolled", window.scrollY > 8);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  function initMobileBar() {
    var bar = document.getElementById("mobile-bar");
    if (!bar) return;
    document.body.classList.add("has-mobile-bar");

    var hero = document.getElementById("hero");
    if (!hero || !("IntersectionObserver" in window)) {
      bar.classList.add("is-visible");
      return;
    }

    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          bar.classList.toggle("is-visible", !entry.isIntersecting);
        });
      },
      { threshold: 0 }
    );
    observer.observe(hero);
  }

  function initReveal() {
    var els = document.querySelectorAll(".reveal");
    if (!els.length) return;
    var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || !("IntersectionObserver" in window)) {
      els.forEach(function (el) {
        el.classList.add("is-visible");
      });
      return;
    }
    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -8% 0px" }
    );
    els.forEach(function (el) {
      observer.observe(el);
    });
  }

  function initAnalytics() {
    document.querySelectorAll("[data-event]").forEach(function (el) {
      el.addEventListener("click", function () {
        var eventName = el.getAttribute("data-event");
        if (eventName) trackEvent(eventName);
      });
    });

    var contacts = document.getElementById("contacts");
    if (contacts && "IntersectionObserver" in window) {
      var seen = false;
      var observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting && !seen) {
              seen = true;
              trackEvent("scroll_contacts");
              observer.disconnect();
            }
          });
        },
        { threshold: 0.3 }
      );
      observer.observe(contacts);
    }
  }

  function initPriceModal() {
    var modal = document.getElementById("price-modal");
    if (!modal) return;
    var form = document.getElementById("price-request-form");
    var status = document.getElementById("price-request-status");
    var openers = document.querySelectorAll("[data-open-price-modal]");
    var closers = modal.querySelectorAll("[data-close-modal]");

    function open() {
      modal.classList.add("is-open");
      modal.setAttribute("aria-hidden", "false");
      var first = modal.querySelector("input, button");
      if (first) first.focus();
      trackEvent("open_price_request");
    }

    function close() {
      modal.classList.remove("is-open");
      modal.setAttribute("aria-hidden", "true");
    }

    openers.forEach(function (btn) {
      btn.addEventListener("click", open);
    });
    closers.forEach(function (btn) {
      btn.addEventListener("click", close);
    });
    modal.addEventListener("click", function (event) {
      if (event.target === modal) close();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && modal.classList.contains("is-open")) close();
    });

    if (!form || !window.BoyarFreshAPI) return;

    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      if (status) {
        status.hidden = true;
        status.className = "form__success";
        status.textContent = "";
      }
      var fd = new FormData(form);
      var payload = {
        email: String(fd.get("email") || "").trim(),
        name: String(fd.get("name") || "").trim() || null,
        company: String(fd.get("company") || "").trim() || null,
        phone: String(fd.get("phone") || "").trim() || null,
        consent: fd.get("consent") === "on",
      };
      try {
        await window.BoyarFreshAPI.warmCsrf();
        var result = await window.BoyarFreshAPI.createPriceRequest(payload);
        form.reset();
        if (status) {
          status.hidden = false;
          status.className = "form__success";
          var message =
            "Запрос принят. Мы отправим актуальный прайс после обработки заявки.";
          if (result && result.account && result.account.created) {
            message +=
              " Создан кабинет — сохраните данные для входа (пароль показывается один раз): email " +
              result.account.email +
              ", пароль " +
              result.account.password +
              ".";
            status.innerHTML =
              "Запрос принят. Мы отправим актуальный прайс после обработки заявки." +
              '<div class="alert alert--info" style="margin-top:0.75rem">' +
              "<p><strong>Создан кабинет.</strong> Сохраните данные для входа — пароль показывается один раз:</p>" +
              "<p>Email: <code>" +
              String(result.account.email || "").replace(/</g, "&lt;") +
              "</code><br>Пароль: <code>" +
              String(result.account.password || "").replace(/</g, "&lt;") +
              "</code></p>" +
              '<p><a href="/account/">Открыть личный кабинет</a></p></div>';
          } else {
            status.textContent = message;
          }
        }
        trackEvent("submit_price_request");
      } catch (err) {
        if (status) {
          status.hidden = false;
          status.className = "form__error";
          status.textContent = err.message || "Не удалось отправить запрос";
        }
      }
    });

    if (window.BoyarFreshAPI) {
      window.BoyarFreshAPI.me()
        .then(function (user) {
          // Never inject admin profile into public request forms.
          if (!user || user.role !== "customer") return;
          if (user.email && form.email) form.email.value = user.email;
          if (user.contact_name && form.name) form.name.value = user.contact_name;
          if (user.company && form.company) form.company.value = user.company;
          if (user.phone && form.phone) form.phone.value = user.phone;
        })
        .catch(function () {});
    }
  }

  function initAuthLinks() {
    if (!window.BoyarFreshAPI) return;

    document.querySelectorAll("[data-auth-logout]").forEach(function (el) {
      el.addEventListener("click", async function (event) {
        event.preventDefault();
        try {
          await window.BoyarFreshAPI.warmCsrf();
          await window.BoyarFreshAPI.logout();
        } catch (_) {}
        location.href = "/";
      });
    });

    window.BoyarFreshAPI.me()
      .then(function (user) {
        document.querySelectorAll("[data-auth-guest]").forEach(function (el) {
          el.hidden = true;
        });
        document.querySelectorAll("[data-auth-user]").forEach(function (el) {
          el.hidden = false;
        });
        document.querySelectorAll("[data-auth-logout]").forEach(function (el) {
          el.hidden = false;
        });
        document.querySelectorAll("[data-user-label]").forEach(function (el) {
          el.textContent = user.contact_name || user.email;
        });
        document.querySelectorAll("[data-auth-admin]").forEach(function (el) {
          el.hidden = user.role !== "admin";
        });
      })
      .catch(function () {
        document.querySelectorAll("[data-auth-guest]").forEach(function (el) {
          el.hidden = false;
        });
        document.querySelectorAll("[data-auth-user]").forEach(function (el) {
          el.hidden = true;
        });
        document.querySelectorAll("[data-auth-admin]").forEach(function (el) {
          el.hidden = true;
        });
        document.querySelectorAll("[data-auth-logout]").forEach(function (el) {
          el.hidden = true;
        });
      });
  }

  function initYandexMetrika() {
    if (!YANDEX_METRIKA_ID) return;
    (function (m, e, t, r, i, k, a) {
      m[i] =
        m[i] ||
        function () {
          (m[i].a = m[i].a || []).push(arguments);
        };
      m[i].l = 1 * new Date();
      for (var j = 0; j < document.scripts.length; j++) {
        if (document.scripts[j].src === r) return;
      }
      k = e.createElement(t);
      a = e.getElementsByTagName(t)[0];
      k.async = 1;
      k.src = r;
      a.parentNode.insertBefore(k, a);
    })(window, document, "script", "https://mc.yandex.ru/metrika/tag.js", "ym");
    ym(YANDEX_METRIKA_ID, "init", {
      clickmap: true,
      trackLinks: true,
      accurateTrackBounce: true,
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initMobileMenu();
    initHeaderShadow();
    initMobileBar();
    initReveal();
    initAnalytics();
    initPriceModal();
    initAuthLinks();
    initYandexMetrika();
    if (window.BoyarFreshCart) window.BoyarFreshCart.refreshBadges();
    if (window.BoyarFreshAPI) window.BoyarFreshAPI.warmCsrf();
  });

  window.BoyarFresh = {
    trackEvent: trackEvent,
  };
})();
