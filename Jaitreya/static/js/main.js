(function () {
  var toast = document.getElementById("toast");
  var badge = document.getElementById("cart-count");
  var timer;

  function showToast(message, ok) {
    if (!toast) return;
    toast.textContent = message;
    toast.className = "toast " + (ok ? "ok" : "err");
    toast.hidden = false;
    clearTimeout(timer);
    timer = setTimeout(function () { toast.hidden = true; }, 2600);
  }

  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!form.matches || !form.matches("[data-add-to-cart]")) return;
    e.preventDefault();
    var btn = form.querySelector("button");
    var label = btn.textContent;
    btn.disabled = true;
    fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "fetch" },
      credentials: "same-origin"
    })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        showToast(d.message, d.ok);
        if (badge) { badge.textContent = d.count; badge.hidden = !d.count; }
        if (d.ok) { btn.textContent = "Added"; setTimeout(function () { btn.textContent = label; btn.disabled = false; }, 1200); }
        else { btn.textContent = label; btn.disabled = false; }
      })
      .catch(function () { form.removeAttribute("data-add-to-cart"); btn.disabled = false; form.submit(); });
  });
})();

/* sort / stock filter submit immediately */
document.addEventListener("change", function (e) {
  if (e.target.matches && e.target.matches("[data-autosubmit]")) e.target.form.submit();
});

/* product gallery thumbnails */
document.addEventListener("click", function (e) {
  var btn = e.target.closest && e.target.closest("[data-gallery-thumb]");
  if (!btn) return;
  var main = document.getElementById("gallery-main");
  if (main) main.src = btn.getAttribute("data-gallery-thumb");
  document.querySelectorAll("[data-gallery-thumb]").forEach(function (b) { b.classList.toggle("active", b === btn); });
});

/* search suggestions */
(function () {
  var input = document.getElementById("q"), list = document.getElementById("suggest");
  if (!input || !list || !input.dataset.suggestUrl) return;
  var timer, idx = -1;

  function hide() { list.hidden = true; list.innerHTML = ""; idx = -1; input.setAttribute("aria-expanded", "false"); }

  function render(items) {
    list.innerHTML = ""; idx = -1;
    if (!items.length) { hide(); return; }
    items.forEach(function (s) {
      var li = document.createElement("li"), a = document.createElement("a");
      var label = document.createElement("span"), meta = document.createElement("small");
      li.setAttribute("role", "option"); a.href = s.url;
      label.textContent = s.label; meta.textContent = s.meta;   /* textContent: never HTML */
      a.appendChild(label); a.appendChild(meta); li.appendChild(a); list.appendChild(li);
    });
    list.hidden = false; input.setAttribute("aria-expanded", "true");
  }

  input.addEventListener("input", function () {
    clearTimeout(timer);
    var v = input.value.trim();
    if (v.length < 2) { hide(); return; }
    timer = setTimeout(function () {
      fetch(input.dataset.suggestUrl + "?q=" + encodeURIComponent(v), { credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (d) { if (input.value.trim() === v) render(d.suggestions); })
        .catch(hide);
    }, 180);
  });

  input.addEventListener("keydown", function (e) {
    var links = list.querySelectorAll("a");
    if (e.key === "Escape") { hide(); return; }
    if (!links.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      var next = e.key === "ArrowDown" ? idx + 1 : (idx < 0 ? links.length - 1 : idx - 1);
      idx = ((next % links.length) + links.length) % links.length;
      links.forEach(function (l, i) { l.classList.toggle("active", i === idx); });
    } else if (e.key === "Enter" && idx >= 0) {
      e.preventDefault(); links[idx].click();
    }
  });

  document.addEventListener("click", function (e) { if (!e.target.closest(".search-box")) hide(); });
})();

/* account dropdown: tap to open on touch devices */
document.addEventListener("click", function (e) {
  var menu = e.target.closest && e.target.closest(".account-menu");
  document.querySelectorAll(".account-menu.open").forEach(function (m) { if (m !== menu) m.classList.remove("open"); });
  if (!menu) return;
  var trigger = e.target.closest(".account-menu > a");
  if (trigger && window.matchMedia("(hover: none), (max-width: 760px)").matches) {
    e.preventDefault();
    menu.classList.toggle("open");
  }
});
