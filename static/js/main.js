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

  var GENERIC_ERROR = "Bir şeyler ters gitti, tekrar dener misin?";

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  /* ---------------------------------------------------------------------
     1. Oy verme: form gönderimini yakala, fetch ile gönder, kartı değiştir.
     --------------------------------------------------------------------- */

  // e.submitter desteklemeyen eski tarayıcılar için son tıklanan seçeneği hatırla.
  var lastOptionButton = null;
  document.addEventListener("click", function (event) {
    var btn = event.target.closest(".vote-form button[name='option']");
    if (btn) lastOptionButton = btn;
  });

  function replaceCard(oldCard, html, celebrate) {
    var tpl = document.createElement("template");
    tpl.innerHTML = html.trim();
    var card = tpl.content.querySelector("[data-poll-card]");
    if (!card || !oldCard) return;
    var animate = !prefersReducedMotion();
    if (animate) card.classList.add("is-filling");
    if (animate && celebrate) card.classList.add("just-voted");
    oldCard.replaceWith(card);
    if (animate) {
      void card.offsetWidth; // çubukları önce 0 genişlikte çiz
      requestAnimationFrame(function () {
        requestAnimationFrame(function () { card.classList.remove("is-filling"); });
      });
    }
    // Klavye kullanıcıları odağı kaybetmesin.
    card.setAttribute("tabindex", "-1");
    card.focus({ preventScroll: true });
  }

  document.addEventListener("submit", function (event) {
    var form = event.target.closest(".vote-form");
    if (!form || !window.fetch) return;

    var submitter = event.submitter || lastOptionButton;
    if (!submitter || submitter.name !== "option" || !form.contains(submitter)) return;
    event.preventDefault();

    var data = new FormData(form);
    data.set("option", submitter.value);
    var buttons = form.querySelectorAll("button");
    buttons.forEach(function (b) { b.disabled = true; });
    form.setAttribute("aria-busy", "true");

    var tokenInput = form.querySelector("input[name='csrfmiddlewaretoken']");
    fetch(form.action, {
      method: "POST",
      body: data,
      credentials: "same-origin",
      headers: {
        "X-Requested-With": "fetch",
        "X-CSRFToken": tokenInput ? tokenInput.value : "",
        "Accept": "application/json"
      }
    })
      .then(function (response) {
        return response.json().then(function (json) { return { status: response.status, json: json }; });
      })
      .then(function (result) {
        var json = result.json || {};
        if (json.html) replaceCard(form.closest("[data-poll-card]"), json.html, json.ok);
        if (!json.ok) {
          toast(json.error || GENERIC_ERROR, result.status === 409 ? "info" : "error");
          if (!json.html) {
            buttons.forEach(function (b) { b.disabled = false; });
            form.removeAttribute("aria-busy");
          }
        }
      })
      .catch(function () {
        toast(GENERIC_ERROR, "error");
        buttons.forEach(function (b) { b.disabled = false; });
        form.removeAttribute("aria-busy");
      });
  });

  /* ---------------------------------------------------------------------
     Silme onayı: data-confirm taşıyan formlar gönderilmeden önce sorar.
     --------------------------------------------------------------------- */

  document.addEventListener("submit", function (event) {
    var form = event.target.closest("form[data-confirm]");
    if (form && !window.confirm(form.getAttribute("data-confirm"))) {
      event.preventDefault();
    }
  });

  /* ---------------------------------------------------------------------
     2. Anket oluşturma formu: seçenek ekle/kaldır, karakter sayaçları.
     --------------------------------------------------------------------- */

  var MIN_OPTIONS = 2;
  var MAX_OPTIONS = 5;

  function initCounters(root) {
    root.querySelectorAll("[data-counter-for]").forEach(function (counter) {
      var input = document.getElementById(counter.getAttribute("data-counter-for"));
      var max = parseInt(counter.getAttribute("data-max"), 10);
      if (!input) return;
      function update() {
        var length = input.value.length;
        counter.textContent = length + "/" + max;
        counter.classList.toggle("is-over", length > max);
      }
      input.addEventListener("input", update);
      update();
    });
  }

  function initPollForm(form) {
    var list = form.querySelector("[data-option-list]");
    var addBtn = form.querySelector("[data-option-add]");
    var tpl = document.getElementById("option-row-template");
    if (!list || !addBtn || !tpl) return;

    function rows() { return Array.prototype.slice.call(list.querySelectorAll("[data-option-row]")); }
    function inputOf(row) { return row.querySelector("input"); }

    function renumber() {
      var all = rows();
      all.forEach(function (row, i) {
        var n = i + 1;
        var input = inputOf(row);
        for (var c = 0; c < MAX_OPTIONS; c++) row.classList.remove("opt-" + c);
        row.classList.add("opt-" + i);
        input.id = "option-" + n;
        input.placeholder = "Seçenek " + n;
        var label = row.querySelector("[data-option-label]");
        label.setAttribute("for", input.id);
        label.textContent = "Seçenek " + n;
        var remove = row.querySelector("[data-option-remove]");
        remove.setAttribute("aria-label", "Seçenek " + n + " alanını kaldır");
        remove.hidden = all.length <= MIN_OPTIONS;
      });
      addBtn.hidden = all.length >= MAX_OPTIONS;
    }

    // JS yokken 5 alan çizilir; boş fazlalıkları kaldırıp 2'ye kadar indir.
    rows().slice().reverse().forEach(function (row) {
      if (rows().length > MIN_OPTIONS && !inputOf(row).value.trim()) row.remove();
    });
    renumber();

    addBtn.addEventListener("click", function () {
      if (rows().length >= MAX_OPTIONS) return;
      var row = tpl.content.firstElementChild.cloneNode(true);
      list.appendChild(row);
      renumber();
      inputOf(row).focus();
    });

    list.addEventListener("click", function (event) {
      var remove = event.target.closest("[data-option-remove]");
      if (!remove || rows().length <= MIN_OPTIONS) return;
      var row = remove.closest("[data-option-row]");
      var index = rows().indexOf(row);
      row.remove();
      renumber();
      var remaining = rows();
      inputOf(remaining[Math.max(0, index - 1)]).focus();
    });

    list.addEventListener("input", function (event) {
      var row = event.target.closest("[data-option-row]");
      if (row) row.classList.remove("is-empty-warning");
    });

    form.addEventListener("submit", function (event) {
      var all = rows();
      var empty = all.filter(function (row) { return !inputOf(row).value.trim(); });
      if (!empty.length) return;
      event.preventDefault();
      empty.forEach(function (row) { row.classList.add("is-empty-warning"); });
      var filled = all.length - empty.length;
      toast(
        filled < MIN_OPTIONS
          ? "En az 2 seçenek yazmalısın."
          : "Boş bir seçenek var: doldur ya da × ile kaldır.",
        "error"
      );
      inputOf(empty[0]).focus();
    });
  }

  /* ---------------------------------------------------------------------
     3. Paylaş: mobilde yerel paylaşım menüsü, diğerlerinde linki kopyala.
     --------------------------------------------------------------------- */

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return new Promise(function (resolve, reject) {
      var area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      area.remove();
      ok ? resolve() : reject();
    });
  }

  document.addEventListener("click", function (event) {
    var link = event.target.closest("[data-share]");
    if (!link) return;
    event.preventDefault();
    var url = link.href; // tarayıcı mutlak adrese çevirir
    var isTouch = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;

    if (navigator.share && isTouch) {
      navigator.share({ title: link.getAttribute("data-share-title") || document.title, url: url })
        .catch(function () { /* kullanıcı vazgeçti */ });
      return;
    }
    copyText(url)
      .then(function () { toast("Link kopyalandı!", "success"); })
      .catch(function () { toast("Link kopyalanamadı, adres çubuğundan kopyalayabilirsin.", "error"); });
  });

  document.addEventListener("DOMContentLoaded", function () {
    var pollForm = document.getElementById("poll-form");
    if (pollForm) {
      initCounters(pollForm);
      initPollForm(pollForm);
    }
  });
})();
