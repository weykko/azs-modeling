"use strict";

// Иконки построены на одной сетке и не требуют внешних ресурсов.
const paths = {
  check: "M5 12l4 4L19 6",
  chevron: "M9 5l7 7-7 7",
  previous: "M14 6l-6 6 6 6",
  next: "M10 6l6 6-6 6",
  overview: "M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3zM9 2v17m6-14v17",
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
const pages = {overview: "Карта сети", stations: "Станции", supplies: "Поставки", compare: "Сравнение стратегий"};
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
  for (const name of ["served", "arrived", "busy", "busy_ticks", "shortage", "revenue", "profit"]) {
    total[name] = sum(rows.map(row => row[name]));
  }
  for (const name of ["sold", "received"]) {
    total[name] = fuels.map((_, i) => sum(rows.map(row => row[name][i])));
  }
  total.share = total.arrived ? 100 * total.served / total.arrived : 0;
  const places = sum(stations.map(s => s.type === "azs" ? 8 : 4));
  total.utilization = 100 * total.busy_ticks / (places * data.config.rate * 1440 * (selected ? 1 : 10));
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

function fuelTable(total, indices) {
  return table(["Марка", "Цена, ₽/л", "Получено, л", "Продано, л", "Выручка"],
    indices.map(i => [fuels[i], num(data.prices[i] / 100, 2), num(total.received[i]),
      num(total.sold[i]), cash(total.sold[i] * data.prices[i])]), "Продажи по маркам");
}


function updateTime() {
  const [from, to] = bounds();
  const levels = run().stations[stationId - 1].stock[hour];
  const label = hour === to ? `День ${to / 24}, 24:00` :
    `День ${Math.floor(hour / 24) + 1}, ${pad(hour % 24)}:00`;
  $("#time").textContent = label;
  $("#timebar").value = hour;
  $("#timebar").style.setProperty("--elapsed", (hour - from) * 100 / (to - from) + "%");
  if (page === "overview") {
    $("#prev-hour").disabled = hour <= from;
    $("#next-hour").disabled = hour >= to;
  }
  $("#timebar").setAttribute("aria-valuetext", label);
  if (page === "overview") return updateMap();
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
