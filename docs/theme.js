"use strict";

// Ставим цвета до первого кадра, в том числе при открытии с диска.
(() => {
  const key = "azs.appearance";
  const system = matchMedia("(prefers-color-scheme: dark)");
  let mode = "system";

  function apply(value) {
    mode = ["light", "dark"].includes(value) ? value : "system";
    const resolved = mode === "system" ? (system.matches ? "dark" : "light") : mode;
    document.documentElement.dataset.theme = resolved;
    const input = document.querySelector('#appearance input[value="' + mode + '"]');
    if (input) input.checked = true;
  }

  try {
    apply(localStorage.getItem(key));
  } catch {
    apply("system");
  }
  system.addEventListener("change", () => apply(mode));
  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) apply(event.newValue);
  });
  document.addEventListener("DOMContentLoaded", () => {
    apply(mode);
    document.getElementById("appearance").addEventListener("change", event => {
      apply(event.target.value);
      try {
        localStorage.setItem(key, mode);
      } catch {
        // При блокировке хранилища выбор действует до закрытия страницы.
      }
    });
  });
})();
