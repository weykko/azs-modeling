"use strict";

// Анимации меняют только представление. Расчёт и навигация их не ждут.
const motion = (() => {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const ease = "cubic-bezier(.22, .8, .22, 1)";
  const active = new Set();
  let lastPage, lastMode;

  function animate(element, frames, duration, delay = 0) {
    if (!element?.animate || reduced.matches) return;
    const animation = element.animate(frames, {duration, delay, easing: ease, fill: "backwards"});
    active.add(animation);
    animation.onfinish = animation.oncancel = () => active.delete(animation);
  }

  function cancel() {
    for (const animation of active) animation.cancel();
    active.clear();
  }
  reduced.addEventListener("change", cancel);

  function reveal(el, distance = 7) {
    animate(el, [
      {opacity: 0, transform: "translateY(" + distance + "px)"},
      {opacity: 1, transform: "none"}
    ], 295);
  }

  // Перед заменой DOM запоминаем видимые уровни, в том числе между кадрами.
  function snapshot() {
    const levels = [];
    if (!reduced.matches) {
      for (const bar of $$(".tank-list .track div, .tank i, .pair .track div")) {
        const axis = bar.closest(".tank") ? "height" : "width";
        levels.push(getComputedStyle(bar)[axis]);
      }
    }
    return {page: lastPage, levels};
  }

  function fills(before) {
    $$(".tank-list .track div, .tank i, .pair .track div").forEach((bar, i) => {
      const axis = bar.closest(".tank") ? "height" : "width";
      const start = before.page === page && before.levels[i];
      animate(bar, [{[axis]: start || "0px"}, {[axis]: bar.style[axis]}],
        start ? 280 : 430, start ? 0 : 32 * i);
    });
  }

  function selectStation(before, pin) {
    reveal($(".site-title"), 4);
    reveal($(".site-stats"), 4);
    fills(before);
    animate(pin.querySelector("span"), [
      {scale: .88}, {scale: 1.09, offset: .54}, {scale: 1}
    ], 340);
  }

  function present(before) {
    const changed = before.page !== page;
    const strategyChanged = lastMode !== mode;
    lastPage = page;
    lastMode = mode;
    $("nav").style.setProperty("--tab-index", Object.keys(pages).indexOf(page));
    cancel();
    if (reduced.matches) return;
    if (changed) {
      reveal($("#content"), 10);
      reveal($("#title"), 4);
      animate($("nav [aria-current] .icon"), [{scale: .9}, {scale: 1.1}, {scale: 1}], 300);
      // Метки появляются от центра к краям карты один раз при открытии раздела.
      $$(".marker").forEach(pin => {
        const radius = Math.hypot(parseFloat(pin.style.left) - 50, parseFloat(pin.style.top) - 50);
        animate(pin, [{opacity: 0, scale: .65}, {opacity: 1, scale: 1.06, offset: .7},
          {opacity: 1, scale: 1}], 315, radius * 2.5);
      });
    }
    fills(before);
    if (page === "stations") {
      animate($(".graph svg"), [{clipPath: "inset(0 100% 0 0)"}, {clipPath: "inset(0)"}],
        changed ? 510 : 300);
    }
    if (page === "supplies" && (changed || strategyChanged)) {
      const start = matchMedia("(max-width: 35rem)").matches ? "scaleX(0)" : "scaleY(0)";
      $$(".stack").forEach((bar, i) => animate(bar, [{transform: start}, {transform: "none"}],
        350, i * 18));
    }
  }

  return {snapshot, present, selectStation, cancel};
})();
