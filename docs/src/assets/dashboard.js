// Страница «Прогресс»: таблица лаб из /api/progress, история попыток из /api/attempts.
(function () {
  "use strict";

  function el(tag, attrs, children) {
    var n = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === "text") n.textContent = attrs[k];
        else if (k === "class") n.className = attrs[k];
        else n.setAttribute(k, attrs[k]);
      });
    }
    (children || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }

  function fmtDate(ts) {
    if (!ts) return "—";
    var d = new Date(ts);
    return d.toLocaleString("ru-RU", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
  }

  function badge(passed, tried) {
    if (!tried) return el("span", { class: "lab-badge lab-badge--none", text: "не сдавалась" });
    return passed
      ? el("span", { class: "lab-badge lab-badge--ok", text: "зачёт" })
      : el("span", { class: "lab-badge lab-badge--fail", text: "нет" });
  }

  function getJSON(url) {
    return fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }

  function base() {
    // Сайт может жить не в корне: путь до /dashboard/ отрезаем.
    return location.pathname.replace(/dashboard\/?$/, "");
  }

  function renderHistory(box, lab) {
    box.replaceChildren(el("p", { class: "lab-dash__state", text: "Загружаю историю…" }));
    getJSON("/api/attempts?lab=" + encodeURIComponent(lab.id)).then(function (data) {
      var head = el("h3", { tabindex: "-1", text: "История: " + lab.id + ". " + lab.title });
      if (!data.attempts.length) {
        box.replaceChildren(head, el("p", { class: "lab-dash__state", text: "Попыток пока нет." }));
        head.focus();
        return;
      }
      var titles = {};
      lab.checks.forEach(function (c) { titles[c.id] = c.title; });
      var list = el("div", { class: "lab-hist" });
      data.attempts.forEach(function (a) {
        var checks = el("ul", { class: "lab-hist__checks" });
        a.checks.forEach(function (c) {
          checks.appendChild(el("li", { class: c.ok ? "is-ok" : "is-fail" }, [
            el("span", { class: "lab-hist__mark", text: c.ok ? "✔" : "✘" }),
            el("span", { text: (titles[c.id] || c.id) + " — " + c.points }),
            c.ok || !c.message ? null : el("div", { class: "lab-hist__msg", text: c.message })
          ]));
        });
        var det = el("details", { class: "lab-hist__item" }, [
          el("summary", null, [
            el("span", { text: fmtDate(a.ts) }),
            el("strong", { text: a.score + " / " + a.max_score }),
            badge(a.passed, true),
            el("span", { class: "lab-hist__host", text: a.hostname || "" })
          ]),
          checks
        ]);
        list.appendChild(det);
      });
      box.replaceChildren(head, list);
      // История рисуется под таблицей (на телефоне — далеко внизу): фокус на заголовок прокручивает
      // к ней и говорит скринридеру, где новый контент.
      head.focus();
    }).catch(function (e) {
      box.replaceChildren(el("p", { class: "lab-dash__state lab-dash__state--err", role: "alert", text: "Не удалось загрузить историю (" + e.message + ")." }));
    });
  }

  function render(root, data) {
    var hist = el("div", { class: "lab-dash__history" });
    var tbody = el("tbody");
    var passedCount = 0;
    data.labs.forEach(function (lab) {
      if (lab.passed) passedCount++;
      var link = el("a", { href: base() + "week" + lab.week + "/" + lab.module + "/", text: lab.id + ". " + lab.title });
      var btn = el("button", { type: "button", class: "md-button lab-dash__btn", text: "История" });
      btn.disabled = !lab.attempts;
      btn.addEventListener("click", function () { renderHistory(hist, lab); });
      var pct = lab.best_score === null ? 0 : Math.round(100 * lab.best_score / lab.max_points);
      var bar = el("span", { class: "lab-bar" }, [el("span", { class: "lab-bar__fill" + (lab.passed ? " is-ok" : "") })]);
      bar.firstChild.style.width = pct + "%";
      tbody.appendChild(el("tr", null, [
        el("th", { scope: "row", class: "lab-dash__title" }, [link]),
        el("td", { class: "lab-dash__num lab-dash__score" }, [
          el("span", { text: lab.best_score === null ? "—" : lab.best_score + " / " + lab.max_points }), bar
        ]),
        el("td", { class: "lab-dash__status" }, [badge(lab.passed, lab.attempts > 0)]),
        el("td", { class: "lab-dash__num lab-dash__tries", "data-label": "попыток: ", text: String(lab.attempts) }),
        el("td", { class: "lab-dash__last", text: fmtDate(lab.last_ts) }),
        el("td", { class: "lab-dash__act" }, [btn])
      ]));
    });
    var table = el("table", { class: "lab-dash__table" }, [
      el("thead", null, [el("tr", null, ["Лаба", "Лучший балл", "Статус", "Попыток", "Последняя", ""].map(function (h) {
        return el("th", { scope: "col", text: h });
      }))]),
      tbody
    ]);
    var summary = el("p", { class: "lab-dash__summary" }, [
      el("strong", { text: passedCount + " из " + data.labs.length }),
      document.createTextNode(" лаб сдано на зачёт.")
    ]);
    var wrap = el("div", { class: "md-typeset__scrollwrap", role: "region", "aria-label": "Прогресс по лабам", tabindex: "0" }, [
      el("div", { class: "md-typeset__table" }, [table])
    ]);
    root.replaceChildren(summary, wrap, hist);
  }

  function init() {
    var root = document.getElementById("lab-dashboard");
    if (!root) return;
    getJSON("/api/progress").then(function (data) { render(root, data); }).catch(function (e) {
      root.replaceChildren(el("p", { class: "lab-dash__state lab-dash__state--err", role: "alert", text: "Не удалось загрузить прогресс (" + e.message + "). Обнови страницу или войди заново." }));
    });
  }

  if (window.document$ && typeof window.document$.subscribe === "function") window.document$.subscribe(init);
  else if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
