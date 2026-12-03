/* Kararsızım — tek JS dosyası. Sayfa JS olmadan da çalışır; burası sadece deneyimi iyileştirir. */
(function () {
  "use strict";

  var TOAST_DURATION = 4000;

  function region() {
    var el = document.getElementById("toast-region");
    if (!el) {
      el = document.createElement("div");
      el.id = "toast-region";
      el.className = "toast-region";
      el.setAttribute("role", "status");
      el.setAttribute("aria-live", "polite");
      document.body.appendChild(el);
    }
    return el;
  }

  function dismiss(toast) {
    if (!toast || toast.classList.contains("is-leaving")) return;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) { toast.remove(); return; }
    toast.classList.add("is-leaving");
    toast.addEventListener("animationend", function () { toast.remove(); }, { once: true });
  }

  function scheduleDismiss(toast) {
    var timer = setTimeout(function () { dismiss(toast); }, TOAST_DURATION);
    // Fare üzerindeyken ya da odaktayken kapanmasın.
    toast.addEventListener("mouseenter", function () { clearTimeout(timer); });
    toast.addEventListener("focusin", function () { clearTimeout(timer); });
    toast.addEventListener("mouseleave", function () { timer = setTimeout(function () { dismiss(toast); }, TOAST_DURATION / 2); });
  }

  /**
   * Toast göster. type: "success" | "error" | "info"
   */
  function toast(message, type) {
    var el = document.createElement("div");
    el.className = "toast toast-" + (type || "info");
    el.setAttribute("data-toast", "");

    var text = document.createElement("span");
    text.className = "toast__text";
    text.textContent = message;

    var close = document.createElement("button");
    close.type = "button";
    close.className = "toast__close";
    close.setAttribute("aria-label", "Kapat");
    close.setAttribute("data-toast-close", "");
    close.textContent = "×";

    el.appendChild(text);
    el.appendChild(close);
    region().appendChild(el);
    scheduleDismiss(el);
    return el;
  }

  document.addEventListener("click", function (event) {
    var btn = event.target.closest("[data-toast-close]");
    if (btn) dismiss(btn.closest("[data-toast]"));
  });

  document.addEventListener("DOMContentLoaded", function () {
    // Sunucudan (Django messages) gelen toast'lar.
    document.querySelectorAll("#toast-region [data-toast]").forEach(scheduleDismiss);
  });

  window.Kararsizim = window.Kararsizim || {};
  window.Kararsizim.toast = toast;
})();
