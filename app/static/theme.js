/* The colour theme chosen on the main page, set before anything is drawn. Without a choice the system decides. */
(() => {
  "use strict";
  const root = document.documentElement;
  root.classList.add("js");
  try {
    const stored = localStorage.getItem("popex-theme");
    if (stored === "light" || stored === "dark") root.setAttribute("data-theme", stored);
  } catch (_) {}
})();
