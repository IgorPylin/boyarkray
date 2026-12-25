(function () {
  "use strict";

  var YANDEX_METRIKA_IDS = [115154316, 115641996];

  function trackEvent(eventName) {
    if (typeof ym === "function") {
      YANDEX_METRIKA_IDS.forEach(function (counterId) {
        if (counterId) ym(counterId, "reachGoal", eventName);
      });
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
          if (user.phone && form.phone) {
            form.phone.value = window.BoyarFreshPhone
              ? window.BoyarFreshPhone.format(user.phone)
              : user.phone;
          }
        })
        .catch(function () {});
    }
  }

  var authModalState = {
    tab: "login",
    returnTo: "",
    opener: null,
    bound: false,
  };

  function passwordToggleHtml(inputId) {
    return (
      '<button type="button" class="auth-password-toggle" data-toggle-password="' +
      inputId +
      '" aria-label="Показать пароль" aria-pressed="false">Показать</button>'
    );
  }

  function ensureAuthModal() {
    var existing = document.getElementById("auth-modal");
    if (existing) return existing;

    var wrap = document.createElement("div");
    wrap.innerHTML =
      '<div class="modal modal--auth" id="auth-modal" aria-hidden="true" role="dialog" aria-modal="true" aria-labelledby="auth-modal-title">' +
      '<div class="modal__dialog modal__dialog--auth">' +
      '<button type="button" class="modal__close auth-modal__close" data-close-auth-modal aria-label="Закрыть">×</button>' +
      '<div class="auth-modal__brand">' +
      '<img src="/assets/images/logo-fresh.svg" alt="" width="36" height="36">' +
      "<span>Боярский Край Фреш</span>" +
      "</div>" +
      '<div class="auth-modal__intro" data-auth-chrome="tabs">' +
      '<h2 class="auth-modal__title" id="auth-modal-title">Добро пожаловать!</h2>' +
      '<p class="auth-modal__subtitle" id="auth-modal-subtitle">Войдите, чтобы управлять вашими заказами</p>' +
      "</div>" +
      '<div class="auth-switcher" role="tablist" aria-label="Вход или регистрация" data-auth-chrome="tabs">' +
      '<button type="button" class="auth-switcher__btn is-active" role="tab" id="auth-tab-login" aria-controls="auth-login-form" aria-selected="true" data-auth-tab="login">Вход</button>' +
      '<button type="button" class="auth-switcher__btn" role="tab" id="auth-tab-register" aria-controls="auth-register-form" aria-selected="false" data-auth-tab="register">Регистрация</button>' +
      "</div>" +
      '<form class="form auth-form" id="auth-login-form" data-auth-panel="login" aria-labelledby="auth-tab-login">' +
      '<label class="form__field"><span class="form__label">Электронная почта</span>' +
      '<input class="form__input" id="auth-login-email" type="email" required autocomplete="email" inputmode="email" placeholder="zakaz@cafe.ru"></label>' +
      '<label class="form__field"><span class="form__label">Пароль</span>' +
      '<div class="auth-password">' +
      '<input class="form__input" id="auth-login-password" type="password" required minlength="8" autocomplete="current-password" placeholder="Не менее 8 символов">' +
      passwordToggleHtml("auth-login-password") +
      "</div></label>" +
      '<div class="auth-form__row-end">' +
      '<button type="button" class="auth-text-btn" data-auth-tab="forgot">Забыли пароль?</button>' +
      "</div>" +
      '<button class="btn btn--primary btn--block" type="submit" data-auth-submit>' +
      '<span data-auth-submit-label>Войти в личный кабинет</span>' +
      "</button>" +
      '<p class="auth-form__footer">Ещё нет аккаунта? <button type="button" class="auth-text-btn" data-auth-tab="register">Зарегистрироваться</button></p>' +
      '<div id="auth-login-status" class="auth-form__status" hidden></div>' +
      "</form>" +
      '<form class="form auth-form" id="auth-register-form" data-auth-panel="register" hidden aria-labelledby="auth-tab-register">' +
      '<label class="form__field"><span class="form__label">Имя</span>' +
      '<input class="form__input" id="auth-register-name" type="text" autocomplete="name" placeholder="Иван Иванов"></label>' +
      '<label class="form__field"><span class="form__label">Название компании</span>' +
      '<input class="form__input" id="auth-register-company" type="text" autocomplete="organization" placeholder="ООО «Кафе Центр»"></label>' +
      '<label class="form__field"><span class="form__label">Телефон</span>' +
      '<input class="form__input" id="auth-register-phone" type="tel" autocomplete="tel" inputmode="tel" placeholder="+7 (999) 123-45-67"></label>' +
      '<label class="form__field"><span class="form__label">Электронная почта *</span>' +
      '<input class="form__input" id="auth-register-email" type="email" required autocomplete="email" inputmode="email" placeholder="zakaz@cafe.ru"></label>' +
      '<label class="form__field"><span class="form__label">Пароль *</span>' +
      '<div class="auth-password">' +
      '<input class="form__input" id="auth-register-password" type="password" required minlength="8" autocomplete="new-password" placeholder="Не менее 8 символов">' +
      passwordToggleHtml("auth-register-password") +
      "</div>" +
      '<span class="form__hint">Минимум 8 символов</span></label>' +
      '<label class="form__check auth-form__consent">' +
      '<input type="checkbox" id="auth-register-consent" required>' +
      "<span>Согласен с <a href=\"/privacy/\" target=\"_blank\" rel=\"noopener\">политикой обработки персональных данных</a></span>" +
      "</label>" +
      '<button class="btn btn--primary btn--block" type="submit" data-auth-submit>' +
      '<span data-auth-submit-label>Создать аккаунт</span>' +
      "</button>" +
      '<p class="auth-form__footer">Уже есть аккаунт? <button type="button" class="auth-text-btn" data-auth-tab="login">Войти</button></p>' +
      '<div id="auth-register-status" class="auth-form__status" hidden></div>' +
      "</form>" +
      '<form class="form auth-form" id="auth-forgot-form" data-auth-panel="forgot" hidden>' +
      '<h2 class="auth-modal__title" id="auth-forgot-title">Восстановление пароля</h2>' +
      '<p class="auth-modal__subtitle">Укажите email — отправим ссылку для сброса пароля, если аккаунт существует.</p>' +
      '<label class="form__field"><span class="form__label">Электронная почта</span>' +
      '<input class="form__input" id="auth-forgot-email" type="email" required autocomplete="email" inputmode="email" placeholder="zakaz@cafe.ru"></label>' +
      '<button class="btn btn--primary btn--block" type="submit" data-auth-submit>' +
      '<span data-auth-submit-label>Отправить ссылку</span>' +
      "</button>" +
      '<p class="auth-form__footer"><button type="button" class="auth-text-btn" data-auth-tab="login">Вернуться ко входу</button></p>' +
      '<div id="auth-forgot-status" class="auth-form__status" hidden></div>' +
      "</form>" +
      '<form class="form auth-form" id="auth-reset-form" data-auth-panel="reset" hidden>' +
      '<h2 class="auth-modal__title">Новый пароль</h2>' +
      '<p class="auth-modal__subtitle">Придумайте новый пароль для входа в кабинет.</p>' +
      '<input type="hidden" id="auth-reset-token">' +
      '<label class="form__field"><span class="form__label">Новый пароль</span>' +
      '<div class="auth-password">' +
      '<input class="form__input" id="auth-reset-password" type="password" required minlength="8" autocomplete="new-password" placeholder="Не менее 8 символов">' +
      passwordToggleHtml("auth-reset-password") +
      "</div></label>" +
      '<button class="btn btn--primary btn--block" type="submit" data-auth-submit>' +
      '<span data-auth-submit-label>Сохранить пароль</span>' +
      "</button>" +
      '<p class="auth-form__footer"><button type="button" class="auth-text-btn" data-auth-tab="login">Вернуться ко входу</button></p>' +
      '<div id="auth-reset-status" class="auth-form__status" hidden></div>' +
      "</form>" +
      "</div></div>";
    document.body.appendChild(wrap.firstElementChild);
    var created = document.getElementById("auth-modal");
    if (window.BoyarFreshPhone) window.BoyarFreshPhone.bindAll(created);
    return created;
  }

  function authCopy(tab) {
    if (tab === "register") {
      return {
        title: "Создайте аккаунт",
        subtitle: "Оформляйте заявки и планируйте регулярные поставки",
      };
    }
    return {
      title: "Добро пожаловать!",
      subtitle: "Войдите, чтобы управлять вашими заказами",
    };
  }

  function setAuthBusy(form, busy) {
    if (!form) return;
    var btn = form.querySelector("[data-auth-submit]");
    var label = form.querySelector("[data-auth-submit-label]");
    form.setAttribute("aria-busy", busy ? "true" : "false");
    if (btn) btn.disabled = Boolean(busy);
    if (label) {
      if (busy) {
        if (!label.getAttribute("data-prev-label")) {
          label.setAttribute("data-prev-label", label.textContent);
        }
        label.textContent = "Подождите…";
      } else if (label.getAttribute("data-prev-label")) {
        label.textContent = label.getAttribute("data-prev-label");
        label.removeAttribute("data-prev-label");
      }
    }
  }

  function showAuthStatus(id, ok, message) {
    var status = document.getElementById(id);
    if (!status) return;
    status.hidden = !message;
    status.className = "auth-form__status " + (ok ? "form__success" : "form__error");
    status.textContent = message || "";
  }

  function setAuthTab(tab) {
    var modal = document.getElementById("auth-modal");
    if (!modal) return;
    var next = tab === "register" || tab === "forgot" || tab === "reset" ? tab : "login";
    authModalState.tab = next;

    modal.querySelectorAll("[data-auth-chrome='tabs']").forEach(function (el) {
      el.hidden = next === "forgot" || next === "reset";
    });

    if (next === "login" || next === "register") {
      var copy = authCopy(next);
      var title = document.getElementById("auth-modal-title");
      var subtitle = document.getElementById("auth-modal-subtitle");
      if (title) title.textContent = copy.title;
      if (subtitle) subtitle.textContent = copy.subtitle;
      modal.querySelectorAll(".auth-switcher [data-auth-tab]").forEach(function (btn) {
        var active = btn.getAttribute("data-auth-tab") === next;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-selected", active ? "true" : "false");
        btn.tabIndex = active ? 0 : -1;
      });
    }

    modal.querySelectorAll("[data-auth-panel]").forEach(function (panel) {
      var show = panel.getAttribute("data-auth-panel") === next;
      panel.hidden = !show;
      if (!show) {
        panel.setAttribute("inert", "");
      } else {
        panel.removeAttribute("inert");
      }
    });

    var focusMap = {
      login: "auth-login-email",
      register: "auth-register-name",
      forgot: "auth-forgot-email",
      reset: "auth-reset-password",
    };
    var field = document.getElementById(focusMap[next]);
    if (field) {
      window.setTimeout(function () {
        field.focus();
      }, 20);
    }
  }

  function rememberAuthReturn() {
    try {
      if (location.pathname.indexOf("/account") === 0) {
        authModalState.returnTo = sessionStorage.getItem("boyar_auth_return") || "/account/";
      } else {
        var cleanSearch = location.search
          .replace(/([?&])auth=1(?=&|$)/g, "$1")
          .replace(/[?&]$/, "")
          .replace(/\?&/, "?");
        authModalState.returnTo = location.pathname + cleanSearch + location.hash;
        sessionStorage.setItem("boyar_auth_return", authModalState.returnTo);
      }
    } catch (_) {
      authModalState.returnTo = "/account/";
    }
  }

  function resolveAuthReturn() {
    try {
      var stored = authModalState.returnTo || sessionStorage.getItem("boyar_auth_return");
      sessionStorage.removeItem("boyar_auth_return");
      if (stored && stored.charAt(0) === "/" && stored.indexOf("//") !== 0) return stored;
    } catch (_) {}
    if (location.pathname.indexOf("/order") === 0) return "/order/";
    return "/account/";
  }

  function lockBodyScroll(lock) {
    if (lock) {
      document.documentElement.style.overflow = "hidden";
      document.body.style.overflow = "hidden";
    } else {
      document.documentElement.style.overflow = "";
      document.body.style.overflow = "";
    }
  }

  function openAuthModal(tab) {
    var modal = ensureAuthModal();
    authModalState.opener = document.activeElement;
    rememberAuthReturn();
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    lockBodyScroll(true);
    setAuthTab(tab || "login");
    trackEvent("open_auth_modal");
  }

  function closeAuthModal() {
    var modal = document.getElementById("auth-modal");
    if (!modal) return;
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
    lockBodyScroll(false);
    var opener = authModalState.opener;
    authModalState.opener = null;
    if (opener && typeof opener.focus === "function") {
      try {
        opener.focus();
      } catch (_) {}
    }
  }

  function bindPasswordToggles(root) {
    root.querySelectorAll("[data-toggle-password]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var input = document.getElementById(btn.getAttribute("data-toggle-password"));
        if (!input) return;
        var show = input.type === "password";
        input.type = show ? "text" : "password";
        btn.textContent = show ? "Скрыть" : "Показать";
        btn.setAttribute("aria-pressed", show ? "true" : "false");
        btn.setAttribute("aria-label", show ? "Скрыть пароль" : "Показать пароль");
      });
    });
  }

  function trapAuthFocus(event) {
    var modal = document.getElementById("auth-modal");
    if (!modal || !modal.classList.contains("is-open") || event.key !== "Tab") return;
    var focusable = modal.querySelectorAll(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
    );
    var list = Array.prototype.filter.call(focusable, function (el) {
      return el.offsetParent !== null && !el.closest("[hidden]");
    });
    if (!list.length) return;
    var first = list[0];
    var last = list[list.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  function initAuthModal() {
    var modal = ensureAuthModal();
    if (authModalState.bound) return;
    authModalState.bound = true;

    document.querySelectorAll("[data-open-auth-modal]").forEach(function (el) {
      el.addEventListener("click", function (event) {
        event.preventDefault();
        var tab = el.getAttribute("data-auth-tab") || "login";
        openAuthModal(tab);
        var menu = document.getElementById("mobile-nav");
        var menuBtn = document.getElementById("menu-btn");
        if (menu) menu.classList.remove("is-open");
        if (menuBtn) menuBtn.setAttribute("aria-expanded", "false");
      });
    });

    modal.querySelectorAll("[data-close-auth-modal]").forEach(function (btn) {
      btn.addEventListener("click", closeAuthModal);
    });
    modal.addEventListener("click", function (event) {
      if (event.target === modal) closeAuthModal();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && modal.classList.contains("is-open")) {
        closeAuthModal();
      }
      trapAuthFocus(event);
    });

    modal.querySelectorAll("[data-auth-tab]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        setAuthTab(btn.getAttribute("data-auth-tab"));
      });
    });

    bindPasswordToggles(modal);

    var loginForm = document.getElementById("auth-login-form");
    if (loginForm) {
      loginForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        showAuthStatus("auth-login-status", false, "");
        setAuthBusy(loginForm, true);
        try {
          await window.BoyarFreshAPI.warmCsrf();
          await window.BoyarFreshAPI.login({
            email: document.getElementById("auth-login-email").value.trim(),
            password: document.getElementById("auth-login-password").value,
          });
          trackEvent("login_success");
          location.href = resolveAuthReturn();
        } catch (err) {
          showAuthStatus("auth-login-status", false, err.message || "Не удалось войти");
          setAuthBusy(loginForm, false);
        }
      });
    }

    var registerForm = document.getElementById("auth-register-form");
    if (registerForm) {
      registerForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        showAuthStatus("auth-register-status", false, "");
        if (!document.getElementById("auth-register-consent").checked) {
          showAuthStatus("auth-register-status", false, "Нужно согласие на обработку персональных данных");
          return;
        }
        var email = document.getElementById("auth-register-email").value.trim();
        var password = document.getElementById("auth-register-password").value;
        setAuthBusy(registerForm, true);
        try {
          await window.BoyarFreshAPI.warmCsrf();
          await window.BoyarFreshAPI.register({
            email: email,
            password: password,
            contact_name: document.getElementById("auth-register-name").value.trim() || null,
            company: document.getElementById("auth-register-company").value.trim() || null,
            phone: document.getElementById("auth-register-phone").value.trim() || null,
          });
          await window.BoyarFreshAPI.login({ email: email, password: password });
          trackEvent("register_success");
          location.href = resolveAuthReturn();
        } catch (err) {
          showAuthStatus("auth-register-status", false, err.message || "Не удалось создать аккаунт");
          setAuthBusy(registerForm, false);
        }
      });
    }

    var forgotForm = document.getElementById("auth-forgot-form");
    if (forgotForm) {
      forgotForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        showAuthStatus("auth-forgot-status", false, "");
        setAuthBusy(forgotForm, true);
        try {
          await window.BoyarFreshAPI.warmCsrf();
          await window.BoyarFreshAPI.forgotPassword({
            email: document.getElementById("auth-forgot-email").value.trim(),
          });
          showAuthStatus(
            "auth-forgot-status",
            true,
            "Если аккаунт с таким email есть, мы отправили ссылку для сброса пароля."
          );
          trackEvent("forgot_password");
        } catch (err) {
          showAuthStatus("auth-forgot-status", false, err.message || "Не удалось отправить ссылку");
        } finally {
          setAuthBusy(forgotForm, false);
        }
      });
    }

    var resetForm = document.getElementById("auth-reset-form");
    if (resetForm) {
      resetForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        showAuthStatus("auth-reset-status", false, "");
        setAuthBusy(resetForm, true);
        try {
          await window.BoyarFreshAPI.warmCsrf();
          await window.BoyarFreshAPI.resetPassword({
            token: document.getElementById("auth-reset-token").value,
            password: document.getElementById("auth-reset-password").value,
          });
          showAuthStatus("auth-reset-status", true, "Пароль обновлён. Теперь можно войти.");
          trackEvent("reset_password");
          window.setTimeout(function () {
            setAuthTab("login");
          }, 900);
        } catch (err) {
          showAuthStatus("auth-reset-status", false, err.message || "Не удалось обновить пароль");
        } finally {
          setAuthBusy(resetForm, false);
        }
      });
    }

    var params = new URLSearchParams(location.search);
    var resetToken = params.get("reset_token") || params.get("token");
    if (resetToken && location.pathname.indexOf("/account") === 0) {
      document.getElementById("auth-reset-token").value = resetToken;
      openAuthModal("reset");
    } else if (/[?&]auth=1(?:&|$)/.test(location.search) || location.hash === "#auth") {
      openAuthModal("login");
    } else if (location.hash === "#register") {
      openAuthModal("register");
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
    var ids = YANDEX_METRIKA_IDS.filter(Boolean);
    if (!ids.length) return;
    window.dataLayer = window.dataLayer || [];
    (function (m, e, t, r, i, k, a) {
      m[i] =
        m[i] ||
        function () {
          (m[i].a = m[i].a || []).push(arguments);
        };
      m[i].l = 1 * new Date();
      for (var j = 0; j < document.scripts.length; j++) {
        if ((document.scripts[j].src || "").indexOf("mc.yandex.ru/metrika/tag.js") !== -1) return;
      }
      k = e.createElement(t);
      a = e.getElementsByTagName(t)[0];
      k.async = 1;
      k.src = r;
      if (a && a.parentNode) {
        a.parentNode.insertBefore(k, a);
      } else {
        (e.head || e.documentElement).appendChild(k);
      }
    })(
      window,
      document,
      "script",
      "https://mc.yandex.ru/metrika/tag.js?id=" + ids[0],
      "ym"
    );
    ids.forEach(function (counterId) {
      ym(counterId, "init", {
        ssr: true,
        webvisor: true,
        clickmap: true,
        ecommerce: "dataLayer",
        referrer: document.referrer,
        url: location.href,
        accurateTrackBounce: true,
        trackLinks: true,
      });
    });
  }

  // Метрику поднимаем сразу при загрузке скрипта, не после остальных init —
  // чтобы ошибка в UI не оставляла сайт без аналитики.
  initYandexMetrika();

  document.addEventListener("DOMContentLoaded", function () {
    initMobileMenu();
    initHeaderShadow();
    initMobileBar();
    initReveal();
    initAnalytics();
    initPriceModal();
    initAuthModal();
    initAuthLinks();
    if (window.BoyarFreshCart) window.BoyarFreshCart.refreshBadges();
    if (window.BoyarFreshAPI) window.BoyarFreshAPI.warmCsrf();
  });

  window.BoyarFresh = {
    trackEvent: trackEvent,
    openAuthModal: openAuthModal,
    closeAuthModal: closeAuthModal,
  };
})();
