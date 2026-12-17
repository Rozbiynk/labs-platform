// Встроенный код (`tail -f файл`, `/слово`) переносится только по пробелам, а не на дефисах и слэшах:
// каждое слово — в <span class="nobr">. Текст при копировании не меняется.
(function () {
  "use strict";

  function wrap(root) {
    root.querySelectorAll(".md-typeset :not(pre) > code:not([data-nobr])").forEach(function (code) {
      code.setAttribute("data-nobr", "");
      if (code.children.length) return;
      var frag = document.createDocumentFragment();
      code.textContent.split(/(\s+)/).forEach(function (part) {
        if (!part) return;
        if (/^\s+$/.test(part)) { frag.appendChild(document.createTextNode(part)); return; }
        var s = document.createElement("span");
        s.className = "nobr";
        s.textContent = part;
        frag.appendChild(s);
      });
      code.replaceChildren(frag);
    });
  }

  function init() { wrap(document); }

  if (window.document$ && typeof window.document$.subscribe === "function") window.document$.subscribe(init);
  else if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
