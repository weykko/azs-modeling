"use strict";

// Иконки построены на одной сетке и не требуют внешних ресурсов.
const paths = {
  overview: "M5 3h4q1 0 1 1v5q0 1-1 1H4q-1 0-1-1V4q0-1 2-1Zm10 0h5q1 0 1 1v5q0 1-1 1h-5q-1 0-1-1V4q0-1 1-1ZM4 14h5q1 0 1 1v5q0 1-1 1H4q-1 0-1-1v-5q0-1 1-1Zm11 0h5q1 0 1 1v5q0 1-1 1h-5q-1 0-1-1v-5q0-1 1-1Z",
  pump: "M2 21h14M4 21V5q0-2 2-2h6q2 0 2 2v16M4 11h10m0 2h2q1 0 1 1v3a2 2 0 0 0 4 0V8l-4-4m4 7h-1q-2 0-2-2V6",
  truck: "M3 17H2V6h13v11H8m7-8h4l3 4v4h-1m-5 0h-1m-7 0a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Zm13 0a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Z",
  compare: "M4 19V9h4v10zm6 0V4h4v15zm6 0v-7h4v7z",
  adjust: "M3 7h9m4 0h5M3 17h4m4 0h10M16 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0Zm-5 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z",
  calendar: "M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM3 10h18M8 3v4m8-4v4",
  download: "M5 15v4q0 2 2 2h10q2 0 2-2v-4M12 3v12m-5-5 5 5 5-5",
  info: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM11 11h1v5m-1 0h2m-1-9v.4",
  close: "M6 6l12 12M6 18 18 6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  play: "M7 4v16l13-8Z", pause: "M8 5v14M16 5v14",
};
const icon = key => `<svg viewBox="0 0 24 24" aria-hidden="true" class="icon"><path d="${paths[key]}"/></svg>`;
const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const fuels = ["АИ-92", "АИ-95", "АИ-98", "ДТ"];
const modes = {critical: "По уровню", periodic: "По времени"};
const pages = {overview: "Обзор сети", stations: "Станции", supplies: "Поставки", compare: "Сравнение стратегий"};
const types = {azs: "АЗС", aazs: "ААЗС", all: "Вся сеть"};
const numeric = [0, 1, 2, 3].map(n => new Intl.NumberFormat("ru-RU", {
  minimumFractionDigits: n, maximumFractionDigits: n, useGrouping: "always"
}));
const num = (value, n = 0) => numeric[n].format(value);
const cash = cents => num(cents / 100, 2) + " ₽";
const millions = cents => num(cents / 1e8, 2) + " млн ₽";
const percent = value => num(value, 2) + " %";
const sum = values => values.reduce((a, b) => a + b, 0);
const pad = n => String(n).padStart(2, "0");
const days = Array.from({length: 10}, (_, i) => i + 1);
const nameOf = id => (id <= 8 ? "АЗС" : "ААЗС") + " № " + pad(id);
const choice = (value, text, selected) =>
  `<option value="${value}" ${value === selected ? "selected" : ""}>${text}</option>`;
let data = window.AZS;
let mode = "critical", page = "overview", day = 0, stationId = 1;
let hour = 240, fuel = 0, player = null;
const run = () => data.strategies[mode];
const period = () => day ? `День ${day}` : "Все 10 дней";
const bounds = () => day ? [(day - 1) * 24, day * 24] : [0, 240];
const tripDay = trip => Math.floor(trip.minute / 1440) + 1;

// Доли считаем после суммирования. Выручка и валовая прибыль хранятся в копейках.
function aggregate(stations, selected = day) {
  const rows = stations.flatMap(s => selected ? [s.days[selected - 1]] : s.days);
  const total = {};
  for (const name of ["served", "arrived", "busy", "shortage", "revenue", "profit"]) {
    total[name] = sum(rows.map(row => row[name]));
  }
  for (const name of ["sold", "received"]) {
    total[name] = fuels.map((_, i) => sum(rows.map(row => row[name][i])));
  }
  total.share = total.arrived ? 100 * total.served / total.arrived : 0;
  total.volume = sum(total.sold);
  return total;
}

function byType(strategy, type, selected = day) {
  return aggregate(strategy.stations.filter(s => type === "all" || s.type === type), selected);
}

function shipping(strategy, selected = day) {
  const trips = strategy.trips.filter(t => !selected || tripDay(t) === selected);
  const two = trips.filter(t => t.size === 2).length;
  const three = trips.length - two;
  const loads = sum(trips.map(t => t.loads.length));
  return {trips, two, three, loads, empty: 2 * two + 3 * three - loads};
}

function table(headers, rows, caption) {
  const layout = headers[0] === "Показатель" ? "scroll compact" : "scroll";
  return `<div class="${layout}" role="region" tabindex="0" aria-label="${caption}"><table>
    <thead><tr>${headers.map(h => `<th scope="col">${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(row => `<tr>${row.map((cell, i) =>
      i ? `<td data-label="${headers[i]}">${cell}</td>` : `<th scope="row">${cell}</th>`).join("")}</tr>`).join("")}</tbody>
    </table></div>`;
}

function metrics(entries) {
  return `<dl class="metrics">${entries.map(([label, value]) =>
    `<div><dt>${label}</dt><dd>${value}</dd></div>`).join("")}</dl>`;
}

function bars(pairs, labels, unit) {
  const max = Math.max(1, ...pairs.map(sum));
  const top = Math.ceil(max / (max > 200 ? 100 : 10)) * (max > 200 ? 100 : 10);
  return `<div class="legend">${labels.map(l => `<span>${l}</span>`).join("")}</div>
    <div class="plot">
      <div class="axis"><span>${num(top)}</span><span>${num(top/2)}</span><span>0</span></div>
      <div class="bars">${pairs.map(([a, b], i) => {
        const d = i + 1;
        const caption = `День ${d}. ${labels[0]} — ${num(a, unit ? 2 : 0)} ${unit}. ${labels[1]} — ${num(b, unit ? 2 : 0)} ${unit}`;
        return `<button data-day="${d}" aria-label="${caption}" title="${caption}" aria-pressed="${day === d}">
          <span class="stack" style="--share:${100 * (a+b)/top}%"><i style="flex:${b}"></i><i style="flex:${a}"></i></span>
          <span class="tick">${d}</span></button>`;
      }).join("")}</div>
    </div>`;
}

function overview() {
  const network = run();
  const total = aggregate(network.stations);
  const stats = ["azs", "aazs"].map(key => byType(network, key));
  const daily = days.map(d => ["azs", "aazs"].map(key => byType(network, key, d).revenue / 1e8));
  const count = shipping(network).trips.length;
  return `<section class="hero">
    <div><h2>Обслужено клиентов</h2>
      <strong>${num(total.share, 2)}<span> %</span></strong>
      <p>${num(total.served)} из ${num(total.arrived)}</p>
      <a href="#compare">Сравнить стратегии ${icon("arrow")}</a>
    </div>
    <img src="station.svg" alt="Миниатюра АЗС с бензовозом у заправочных колонок">
  </section>
  ${metrics([["Выручка", millions(total.revenue)], ["Продано топлива", num(total.volume) + " л"], ["Рейсы бензовозов", num(count)]])}
  <div class="overview-grid">
    <section><h2>Выручка по дням <small>млн ₽</small></h2>
      ${bars(daily, ["АЗС", "ААЗС"], "млн ₽")}
    </section>
    <section class="breakdown"><h2>Обслуживание</h2>
      ${stats.map((s, i) => `<div>
        <div class="top"><b>${i ? "Мини-ААЗС" : "АЗС"}</b><b>${percent(s.share)}</b></div>
        <div class="track"><div style="width:${s.share}%"></div></div>
        <p>${num(s.served)} из ${num(s.arrived)} клиентов</p>
      </div>`).join("")}
    </section>
  </div>
  <section><h2>Показатели по типам станций</h2>
    ${table(["Показатель", "АЗС", "ААЗС", "Вся сеть"], [
      ["Выручка", s => cash(s.revenue)], ["Принято топлива, л", s => num(sum(s.received))],
      ["Продано, л", s => num(s.volume)], ["Валовая прибыль¹", s => cash(s.profit)],
      ["Обслужено", s => num(s.served)], ["Нет мест", s => num(s.busy)], ["Нет топлива", s => num(s.shortage)],
    ].map(([label, f]) => [label, ...[...stats, total].map(f)]), "Результаты по типам")}
    <p>¹ Расчёт при условной марже 5 ₽/л. Затраты на доставку не заданы.</p>
  </section>
  <section><h2>Оборот топлива</h2>${fuelTable(total, [0, 1, 2, 3])}</section>`;
}

function fuelTable(total, indices) {
  return table(["Марка", "Цена, ₽/л", "Получено, л", "Продано, л", "Выручка"],
    indices.map(i => [fuels[i], num(data.prices[i] / 100, 2), num(total.received[i]),
      num(total.sold[i]), cash(total.sold[i] * data.prices[i])]), "Продажи по маркам");
}

function stations() {
  const list = run().stations;
  const s = list[stationId - 1];
  const indices = fuels.map((_, i) => i).filter(i => s.capacity[i]);
  if (!indices.includes(fuel)) fuel = 0;
  const total = aggregate([s]);
  const [from, to] = bounds();
  return `<section class="station">
    <div class="top">
      <select id="station" aria-label="Выбрать станцию">${list.map(item =>
        choice(item.id, nameOf(item.id), stationId)).join("")}</select>
      <span>${s.type === "azs" ? "4 ТРК · 8 мест" : "2 ТРК · 4 места"}</span>
    </div>
    <div class="tanks" role="group" aria-label="Показать динамику запаса">
      ${indices.map(i => `<button data-fuel="${i}" aria-pressed="${i === fuel}">
        <b>${fuels[i]}</b><span class="tank"><i></i></span><span class="amount"></span>
        <small>из ${num(s.capacity[i])} л</small></button>`).join("")}
    </div>
    <div class="top"><h2>Запас ${fuels[fuel]}, л</h2><output id="time" for="timebar"></output></div>
    ${line(s, from, to)}
    <div class="controls">
      <button id="play" class="primary round" aria-label="Воспроизвести">${icon("play")}</button>
      <input type="range" id="timebar" min="${from}" max="${to}" value="${hour}" aria-label="Модельное время">
    </div>
    <p>Остатки на границе каждого часа. ${mode === "critical" ? "Пунктир показывает порог заказа." : ""}</p>
  </section>
  <section><h2>${nameOf(s.id)} · ${period().toLowerCase()}</h2>
    ${metrics([["Доля обслуженных", percent(total.share)], ["Выручка", cash(total.revenue)], ["Валовая прибыль¹", cash(total.profit)]])}
    ${fuelTable(total, indices)}
    <p>¹ При марже 5 ₽/л до расходов на доставку.</p>
  </section>
  <section><h2>Все станции</h2>
    ${table(["Станция", "Клиенты", "Обслужено", "Доля", "Нет мест", "Нет топлива", "Выручка"],
      list.map(item => {
        const a = aggregate([item]);
        return [`<button class="link" data-station="${item.id}">${nameOf(item.id)}</button>`,
          num(a.arrived), num(a.served), percent(a.share), num(a.busy), num(a.shortage), cash(a.revenue)];
      }), "Все станции")}
  </section>`;
}

function line(s, from, to) {
  const limit = s.capacity[fuel];
  const points = s.stock.slice(from, to + 1).map((v, i) =>
    `${1000*i/(to-from)},${160 - v[fuel]*160/limit}`).join(" ");
  const threshold = 160 * (1 - data.config.threshold / 100);
  return `<div class="lineplot">
    <div class="axis"><span>${num(limit)}</span><span>${num(limit/2)}</span><span>0</span></div>
    <div class="graph">
      <svg viewBox="0 0 1000 160" preserveAspectRatio="none" role="img" aria-label="Запас ${fuels[fuel]} по часам, значения доступны на шкале времени">
        <polygon points="0,160 ${points} 1000,160" fill="currentColor" opacity=".09"/>
        <polyline points="${points}" stroke="currentColor" fill="none" vector-effect="non-scaling-stroke" stroke-width="2"/>
        ${mode === "critical" ? `<path d="M0 ${threshold}h1000" class="limit" stroke-dasharray="6 5" vector-effect="non-scaling-stroke"/>` : ""}
      </svg>
      <span class="cursor"></span>
      <div class="ticks">${(day ? ["00:00", "06:00", "12:00", "18:00", "24:00"] :
        ["Старт", "2 дня", "4 дня", "6 дней", "8 дней", "10 дней"]).map(x => `<span>${x}</span>`).join("")}</div>
    </div>
  </div>`;
}

function updateTime() {
  const [from, to] = bounds();
  const levels = run().stations[stationId - 1].stock[hour];
  const label = hour === to ? `День ${to / 24}, 24:00` :
    `День ${Math.floor(hour / 24) + 1}, ${pad(hour % 24)}:00`;
  $("#time").textContent = label;
  $("#timebar").value = hour;
  $("#timebar").setAttribute("aria-valuetext", label);
  $(".cursor").style.left = 100 * (hour - from) / (to - from) + "%";
  $$("[data-fuel]").forEach((button, i) => {
    const capacity = run().stations[stationId - 1].capacity[i];
    button.querySelector(".amount").textContent = num(levels[i]) + " л";
    button.querySelector("i").style.height = 100 * levels[i] / capacity + "%";
  });
}

function stop() {
  clearInterval(player);
  player = null;
  if ($("#play")) {
    $("#play").innerHTML = icon("play");
    $("#play").setAttribute("aria-label", "Воспроизвести");
  }
}

function play() {
  if (player !== null) return stop();
  const [from, to] = bounds();
  if (hour === to) hour = from;
  updateTime();
  $("#play").innerHTML = icon("pause");
  $("#play").setAttribute("aria-label", "Пауза");
  player = setInterval(() => {
    hour++;
    updateTime();
    if (hour >= to) stop();
  }, day ? 600 : 180);
}

function supplies() {
  const total = shipping(run());
  const daily = days.map(d => shipping(run(), d));
  const twoLabel = "2 секции", threeLabel = "3 секции";
  return `${metrics([["Рейсы", num(total.trips.length)], ["Заказано, л", num(total.loads * 6000)],
    ["Свободных секций", num(total.empty)]])}
  <section>
    <h2>Рейсы по дням</h2>
    ${bars(daily.map(d => [d.two, d.three]), [twoLabel, threeLabel], "")}
    ${table(["День", twoLabel, threeLabel, "Всего", "Заказано, л", "Получено, л"],
      daily.map((d, i) => [`<button class="link" data-day="${i+1}" aria-pressed="${day===i+1}">${i+1}</button>`,
        num(d.two), num(d.three), num(d.trips.length), num(d.loads * 6000),
        num(sum(aggregate(run().stations, i + 1).received))]), "Число рейсов за сутки")}
    <p>Рейс учитывается в день заказа. Доставка занимает ${data.config.delay} мин. Поставка на границе суток относится к следующему дню.</p>
  </section>
  <section>
    <div class="top"><h2>Журнал рейсов</h2>
      <select id="destination" aria-label="Пункт назначения"><option value="0">Все станции</option>
      ${run().stations.map(s => choice(s.id, nameOf(s.id))).join("")}</select></div>
    <p>В каждой загруженной секции 6 000 л. Время заказа указано на конец минуты.</p>
    <div id="journal"></div>
  </section>`;
}

function journal(index = 0) {
  const id = Number($("#destination").value);
  const trips = shipping(run()).trips.filter(t => !id || t.loads.some(([n]) => n === id));
  const clock = minutes => pad(Math.floor(minutes / 60)) + ":" + pad(minutes % 60);
  const pageSize = 12;
  const start = pageSize * index;
  const rows = trips.slice(start, start + pageSize).map(t => {
    const arrival = t.minute + 1 + data.config.delay;
    const arrive = arrival >= 14400 ? "В пути" : `${Math.floor(arrival / 1440) + 1} · ${clock(arrival % 1440)}`;
    const loads = t.loads.map(([n, f]) => `${nameOf(n)} · ${fuels[f]}`);
    if (loads.length < t.size) loads.push("Пустая");
    return [`${tripDay(t)} · ${clock(t.minute % 1440 + 1)}`, arrive, t.size, loads.join("<br>")];
  });
  $("#journal").innerHTML = !rows.length ? "<p>За выбранный период рейсов нет.</p>" :
    table(["Заказ, день и час", "Прибытие", "Секций", "Получатели и марки"], rows, "Маршруты") +
    `<div class="top pager"><button data-index="${index-1}" ${index ? "" : "disabled"}>Назад</button>
    <span>${num(start+1)}–${num(start+rows.length)} из ${num(trips.length)}</span>
    <button data-index="${index+1}" ${start+pageSize >= trips.length ? "disabled" : ""}>Далее</button></div>`;
}

function compare() {
  const scenarios = Object.values(data.strategies);
  const shippingStats = scenarios.map(s => shipping(s));
  const [a, b] = scenarios.map(s => aggregate(s.stations));
  const delta = a.share - b.share;
  const difference = (value, format = num) =>
    (value > 0 ? "+" : value < 0 ? "−" : "") + format(Math.abs(value));
  const metricRow = (label, first, second, fmt = num, diff = fmt) =>
    [label, fmt(first), fmt(second), difference(first - second, diff)];
  const headers = ["Показатель", "По уровню", "По времени", "Разница"];
  const [c, p] = shippingStats;
  const summary = delta === 0 ? "Доля обслуженных клиентов одинакова." :
    `По уровню обслужено на ${num(Math.abs(a.served-b.served))} клиентов ${delta > 0 ? "больше" : "меньше"}.`;
  return `<section class="comparison"><h2>${summary}</h2>
    <p>Общий поток — ${num(a.arrived)} клиентов. В последнем столбце из результата по уровню вычтен результат по времени.</p>
    ${table(headers, [
      metricRow("Доля обслуженных", a.share, b.share, percent, v => num(v, 2) + " п. п."),
      metricRow("Обслужено", a.served, b.served), metricRow("Нет мест", a.busy, b.busy),
      metricRow("Нет топлива", a.shortage, b.shortage), metricRow("Продано, л", a.volume, b.volume),
      metricRow("Выручка", a.revenue, b.revenue, cash), metricRow("Валовая прибыль¹", a.profit, b.profit, cash),
      metricRow("Рейсы", c.trips.length, p.trips.length), metricRow("Две секции", c.two, p.two),
      metricRow("Три секции", c.three, p.three), metricRow("Пустые секции", c.empty, p.empty)
    ], "Сравнение по сети")}
    <p>¹ При марже 5 ₽/л. Для оценки чистой прибыли нужны закупочные цены, стоимость рейсов и другие расходы.</p>
  </section>
  ${["azs", "aazs"].map(key => {
    const [x, y] = scenarios.map(s => byType(s, key));
    return `<section><h2>${types[key]}</h2>${table(headers, [
      metricRow("Прибыло", x.arrived, y.arrived),
      metricRow("Обслужено", x.served, y.served),
      metricRow("Доля обслуженных", x.share, y.share, percent, v => num(v, 2) + " п. п."),
      metricRow("Выручка", x.revenue, y.revenue, cash),
    ], types[key])}</section>`;
  }).join("")}`;
}

function render() {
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
  $(".segmented").hidden = page === "compare";
  const rules = [`Порог ${cfg.threshold} %`, `Интервал ${cfg.interval} мин`];
  const text = [page === "compare" ? rules.join(" · ") : rules[Number(mode === "periodic")],
    `Доставка ${cfg.delay} мин`];
  if (cfg.capacity === "general") text.push("42 / 24 тыс. л");
  if (cfg.seed !== window.AZS.config.seed || cfg.rate !== window.AZS.config.rate)
    text.push(`Зерно ${cfg.seed} · ${cfg.rate} л/мин`);
  $("#rule").textContent = text.join(" · ");
  $("#content").innerHTML = {overview, stations, supplies, compare}[page]();
  if (page === "stations") {
    updateTime();
    $("#timebar").oninput = event => {
      stop();
      hour = +event.target.value;
      updateTime();
    };
    $("#play").onclick = play;
    $("#station").onchange = event => {
      stationId = +event.target.value;
      render();
      $("#station").focus({preventScroll: true});
    };
  }
  if (page === "supplies") {
    journal();
    $("#destination").onchange = () => journal();
  }
}

function openDetails(title, html) {
  stop();
  $("#detailTitle").textContent = title;
  $("#body").innerHTML = html;
  $("#details").showModal();
  $("#details").scrollTop = 0;
}

function showModel() {
  const c = data.config;
  const stations = run().stations;
  openDetails("О модели", `<p>Задание 2025_А7. За 10 суток две сети получают одни и те же заявки. Меняется только правило снабжения. Зерно генератора — ${c.seed}.</p>
    <h3>Клиенты</h3><p>На каждую из 56 колонок приходится один источник заявок. Интервал — 0, 1 или 2 минуты. Объём — от 20 до 199 л. Марки равновероятны. За АИ-98 и ДТ едут на АЗС. Для АИ-92 и АИ-95 тип станции выбирается с вероятностью ½, затем случайно выбирается станция этого типа.</p>
    <p>На колонке два места. Время заправки — объём, делённый на ${c.rate} л/мин, с округлением вверх. Продажа учитывается в начале. Без свободного места или полного запрошенного объёма клиент уезжает.</p>
    <h3>Запасы и цены</h3>${table(["Марка", "АЗС, л", "ААЗС, л", "₽/л"], fuels.map((f,i) =>
      [f, num(stations[0].capacity[i]), stations[8].capacity[i] ? num(stations[8].capacity[i]) : "—", num(data.prices[i]/100,2)]), "Ёмкости и цены")}
    <p>Сначала баки полны. В задании указаны разные объёмы. Основной вариант следует разбивке по маркам. В параметрах можно выбрать 42 и 24 тыс. л на вид.</p>
    <h3>Поставки</h3><p>Менеджер проверяет остатки в конце минуты. По уровню заказ возможен при запасе не выше ${c.threshold} %, по времени — каждые ${c.interval} мин. Заказывается максимум целых секций по 6 000 л с учётом топлива в пути.</p>
    <p>Общий заказ сети распределяется по двух- и трёхсекционным машинам. Одна секция вмещает одну марку для одной станции. Через ${c.delay} мин все секции рейса сливаются целиком. Найм не ограничен.</p>
    <h3>Показатели</h3><p>Доля обслуживания — число заправившихся клиентов, делённое на все обращения за период. Выручка равна сумме продаж по ценам из задания. Валовая прибыль условна и рассчитана при марже 5 ₽/л без логистики.</p>`);
}

const setup = $("#setup");
function fillForm(config) {
  for (const [key, value] of Object.entries(config)) {
    const field = setup.elements.namedItem(key);
    field.value = value;
    field.readOnly = !window.LOCAL_MODEL;
  }
  $("#status").textContent = "";
  $("#help").textContent = window.LOCAL_MODEL ?
    "Обе стратегии получат один поток заявок. Расчёт займёт несколько секунд." :
    "Доступны два готовых варианта ёмкостей. Чтобы менять остальные параметры, запустите python -m azs serve и откройте локальный сайт.";
  $(".primary[type=submit]").textContent = window.LOCAL_MODEL ? "Рассчитать" : "Применить";
}

let controller;
setup.onsubmit = async event => {
  event.preventDefault();
  const config = Object.fromEntries(new FormData(setup));
  for (const key of Object.keys(config)) if (key !== "capacity") config[key] = +config[key];
  if (window.LOCAL_MODEL) {
    controller = new AbortController();
    $("#status").textContent = "Идёт моделирование…";
    const fields = [...setup.elements];
    fields.forEach(field => field.disabled = true);
    try {
      const response = await fetch("simulate", {method: "POST",
        headers: {"Content-Type": "application/json"}, body: JSON.stringify(config),
        signal: controller.signal});
      if (!response.ok) throw Error();
      data = await response.json();
    } catch (error) {
      if (error.name !== "AbortError") $("#status").textContent =
        "Не удалось выполнить расчёт. Проверьте параметры и запущен ли локальный сервер.";
      return;
    } finally {
      controller = null;
      fields.forEach(field => field.disabled = false);
    }
  } else {
    data = config.capacity === "detailed" ? window.AZS : window.GENERAL;
  }
  $("#settings").close();
  render();
};

function download(content, extension, mime) {
  const anchor = document.createElement("a");
  anchor.href = URL.createObjectURL(new Blob([content], {type: mime}));
  anchor.download = `azs-${data.config.capacity}-${data.config.seed}.${extension}`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(anchor.href), 1000);
}

function downloadCSV() {
  const rows = [["Стратегия", "Сутки", "Тип", "Прибыло", "Обслужено", "Доля, %", "Нет мест",
    "Нет топлива", "Продано, л", "Выручка, ₽", "Валовая прибыль, ₽", "2 секции", "3 секции"]];
  const decimal = n => n.toFixed(2).replace(".", ",");
  for (const [key, strategy] of Object.entries(data.strategies)) {
    for (const d of [...days, 0]) {
      const trips = shipping(strategy, d);
      for (const type of Object.keys(types)) {
        const a = byType(strategy, type, d);
        rows.push([modes[key], d || "Итог", types[type], a.arrived, a.served, decimal(a.share), a.busy,
          a.shortage, a.volume, decimal(a.revenue/100), decimal(a.profit/100),
          ...(type === "all" ? [trips.two, trips.three] : ["", ""])]);
      }
    }
  }
  download("\uFEFF" + rows.map(r => r.join(";")).join("\r\n"), "csv", "text/csv;charset=utf-8");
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
  mode = b.dataset.mode;
  render();
});
$("#content").onclick = event => {
  const b = event.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.fuel !== undefined) {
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
    selectDay(day === +d.day ? 0 : +d.day);
    $(`${isChart ? ".bars" : "table"} [data-day="${d.day}"]`)?.focus({preventScroll: true});
  }
};
window.addEventListener("hashchange", navigate);
navigate();
