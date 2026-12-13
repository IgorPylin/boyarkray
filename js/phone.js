(function () {
  "use strict";

  function digitsOnly(value) {
    return String(value || "").replace(/\D/g, "");
  }

  function normalizeRuDigits(raw) {
    var digits = digitsOnly(raw);
    if (!digits) return "";
    if (digits.charAt(0) === "8") digits = "7" + digits.slice(1);
    if (digits.charAt(0) !== "7") digits = "7" + digits;
    return digits.slice(0, 11);
  }

  function formatRuPhone(value) {
    var digits = normalizeRuDigits(value);
    if (!digits) return "";
    var out = "+7";
    var rest = digits.slice(1);
    if (rest.length) out += " (" + rest.slice(0, 3);
    if (rest.length >= 3) out += ")";
    if (rest.length > 3) out += " " + rest.slice(3, 6);
    if (rest.length > 6) out += "-" + rest.slice(6, 8);
    if (rest.length > 8) out += "-" + rest.slice(8, 10);
    return out;
  }

  function isCompleteRuPhone(value) {
    return normalizeRuDigits(value).length === 11;
  }

  function bindPhoneMask(input) {
    if (!input || input.dataset.phoneMaskBound === "1") return;
    input.dataset.phoneMaskBound = "1";
    input.setAttribute("inputmode", "tel");
    input.setAttribute("autocomplete", input.getAttribute("autocomplete") || "tel");
    input.setAttribute("placeholder", input.getAttribute("placeholder") || "+7 (999) 123-45-67");
    input.setAttribute("maxlength", "18");

    if (input.value) input.value = formatRuPhone(input.value);

    input.addEventListener("focus", function () {
      if (!input.value) input.value = "+7 (";
    });

    input.addEventListener("blur", function () {
      var digits = normalizeRuDigits(input.value);
      if (!digits || digits === "7") {
        input.value = "";
        return;
      }
      input.value = formatRuPhone(digits);
    });

    input.addEventListener("input", function () {
      var start = input.selectionStart;
      var before = input.value;
      var formatted = formatRuPhone(before);
      input.value = formatted;
      // Keep caret near the end while typing; good enough for phone masks.
      var pos = formatted.length;
      if (typeof start === "number" && before.length > formatted.length) {
        pos = Math.max(0, Math.min(formatted.length, start - (before.length - formatted.length)));
      }
      try {
        input.setSelectionRange(pos, pos);
      } catch (_) {}
    });

    input.addEventListener("keydown", function (event) {
      if (event.key !== "Backspace") return;
      var digits = normalizeRuDigits(input.value);
      if (digits.length <= 1) {
        event.preventDefault();
        input.value = "";
      }
    });

    var form = input.form;
    if (form && form.dataset.phoneMaskSubmit !== "1") {
      form.dataset.phoneMaskSubmit = "1";
      form.addEventListener(
        "submit",
        function () {
          form.querySelectorAll('input[type="tel"]').forEach(function (el) {
            if (el.value) el.value = formatRuPhone(el.value);
          });
        },
        true
      );
    }
  }

  function bindPhoneMasks(root) {
    var scope = root || document;
    scope.querySelectorAll('input[type="tel"]').forEach(bindPhoneMask);
  }

  window.BoyarFreshPhone = {
    format: formatRuPhone,
    digits: normalizeRuDigits,
    isComplete: isCompleteRuPhone,
    bind: bindPhoneMask,
    bindAll: bindPhoneMasks,
  };

  document.addEventListener("DOMContentLoaded", function () {
    bindPhoneMasks(document);
  });
})();
