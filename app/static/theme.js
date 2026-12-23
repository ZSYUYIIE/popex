/* The colour theme chosen on the main page, set before anything is drawn. */
(() => {
  "use strict";
  const root = document.documentElement;
  try {
    const stored = localStorage.getItem("popex-theme");
    if (stored === "light") root.setAttribute("data-theme", "light");
    else if (stored === "system") root.removeAttribute("data-theme");
  } catch (_) {}
})();
