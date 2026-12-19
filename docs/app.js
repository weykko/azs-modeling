"use strict";

function render() {
  const before = motion.snapshot();
  stop();
  $("#title").textContent = pages[page];
  document.title = pages[page] + " — Сеть АЗС";
  $$("nav a").forEach(a => {
    if (a.hash === "#" + page) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  $("#period").value = day;
  $$("[data-mode]").forEach(b => b.setAttribute("aria-pressed", b.dataset.mode === mode));
  const cfg = data.config;
  $(".strategy-title").hidden = page === "compare";
  $(".segmented").hidden = page === "compare";
  const rules = [`Порог ${cfg.threshold} %`, `Интервал ${cfg.interval} мин`];
  const text = [page === "compare" ? rules.join(" · ") : rules[Number(mode === "periodic")],
    `Доставка ${cfg.delay} мин`];
  if (cfg.capacity === "general") text.push("42 / 24 тыс. л");
  if (cfg.seed !== window.AZS.config.seed || cfg.rate !== window.AZS.config.rate)
    text.push(`Зерно ${cfg.seed} · ${cfg.rate} л/мин`);
  $("#rule").textContent = text.join(" · ");
  $("#content").innerHTML = {overview, stations, supplies, compare}[page]();
  if (page === "overview") inspectStation();
  if (page === "stations" || page === "overview") {
    updateTime();
    $("#timebar").oninput = event => {
      motion.cancel();
      stop();
      hour = +event.target.value;
      updateTime();
    };
    $("#play").onclick = () => {
      motion.cancel();
      play();
    };
    if (page === "stations") $("#station").onchange = event => {
      stationId = +event.target.value;
      render();
      $("#station").focus({preventScroll: true});
    };
  }
  if (page === "supplies") {
    journal();
    $("#destination").onchange = () => journal();
  }
  motion.present(before);
}

function selectDay(next) {
  day = next;
  hour = bounds()[1];
  render();
}

function navigate() {
  const key = location.hash.slice(1);
  page = Object.hasOwn(pages, key) ? key : "overview";
  render();
  window.scrollTo(0, 0);
}

$$("[data-icon]").forEach(el => el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon)));
$$("[data-close]").forEach(b => b.onclick = () => b.closest("dialog").close());
$$(".about").forEach(b => b.onclick = showModel);
$("#period").innerHTML = choice(0, "10 дней") + days.map(d => choice(d, "День " + d)).join("");
$("#period").onchange = event => selectDay(+event.target.value);
$("#options").onclick = () => {
  stop();
  fillForm(data.config);
  $("#settings").showModal();
};
$("#settings").onclose = () => controller?.abort();
$("#defaults").onclick = () => fillForm(window.AZS.config);
$("#export").onclick = () => {
  openDetails("Скачать данные", `<p>Обе стратегии за все 10 дней с текущими параметрами.</p>
    <div class="downloads"><button id="csv">${icon("download")} Сводка по дням · CSV</button>
    <button id="json">${icon("download")} Полный расчёт · JSON</button></div>`);
  $("#csv").onclick = downloadCSV;
  $("#json").onclick = () => download(JSON.stringify(data), "json", "application/json");
};
$$("[data-mode]").forEach(b => b.onclick = () => {
  if (mode === b.dataset.mode) return;
  mode = b.dataset.mode;
  render();
});
$("#content").onclick = event => {
  const b = event.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.pin) {
    if (stationId === +d.pin) return;
    const before = motion.snapshot();
    stationId = +d.pin;
    inspectStation();
    updateMap();
    motion.selectStation(before, b);
  }
  if (d.fuel !== undefined) {
    if (fuel === +d.fuel) return;
    fuel = +d.fuel;
    render();
    $(`[data-fuel="${fuel}"]`).focus({preventScroll: true});
  }
  if (d.station) {
    stationId = +d.station;
    render();
    $("#station").focus();
    window.scrollTo(0, 0);
  }
  if (d.index) {
    journal(+d.index);
    $("#journal").scrollIntoView({block: "start"});
    $("#journal .scroll")?.focus({preventScroll: true});
  }
  if (d.day) {
    const isChart = b.closest(".bars");
    const section = b.closest("details");
    selectDay(day === +d.day ? 0 : +d.day);
    if (section) $(".bars").closest("details").open = true;
    $(`${isChart ? ".bars" : "table"} [data-day="${d.day}"]`)?.focus({preventScroll: true});
  }
};
window.addEventListener("hashchange", navigate);
navigate();
