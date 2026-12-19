"use strict";

function stations() {
  const list = run().stations;
  const s = list[stationId - 1];
  const indices = fuels.map((_, i) => i).filter(i => s.capacity[i]);
  if (!indices.includes(fuel)) fuel = 0;
  const total = aggregate([s]);
  const [from, to] = bounds();
  return `<div class="side-detail station">
    <div class="top">
      <select id="station" aria-label="Выбрать станцию">${list.map(item =>
        choice(item.id, nameOf(item.id), stationId)).join("")}</select>
      <span>${s.type === "azs" ? "4 ТРК · 8 мест" : "2 ТРК · 4 места"}</span>
    </div>
    <div class="tanks" role="group" aria-label="Показать динамику запаса">
      ${indices.map(i => `<button data-fuel="${i}" aria-pressed="${i === fuel}">
        <b>${fuels[i]}</b><span class="amount"></span><span class="tank"><i></i></span>
        <small>из ${num(s.capacity[i])} л</small></button>`).join("")}
    </div>
  </div>
  <section class="station">
    <div class="top"><h2>Запас ${fuels[fuel]}, л</h2><output id="time" for="timebar"></output></div>
    ${line(s, from, to)}
    <div class="controls">
      <button id="play" class="primary round" aria-label="Воспроизвести">${icon("play")}</button>
      <input type="range" id="timebar" min="${from}" max="${to}" value="${hour}" aria-label="Модельное время">
    </div>
    ${mode === "critical" ? `<p class="threshold">Порог заказа · ${data.config.threshold} %</p>` : ""}
  </section>
  <section><h2>${nameOf(s.id)} · ${period().toLowerCase()}</h2>
    ${metrics([["Доля обслуженных", percent(total.share)], ["Загрузка мест", percent(total.utilization)], ["Выручка", cash(total.revenue)]])}
    ${fuelTable(total, indices)}
    <p>Валовая прибыль при марже 5 ₽/л — ${cash(total.profit)}.</p>
  </section>
  <details class="all-stations"><summary>Все станции</summary>
    ${table(["Станция", "Клиенты", "Обслужено", "Доля", "Нет мест", "Нет топлива", "Выручка"],
      list.map(item => {
        const a = aggregate([item]);
        return [`<button class="link" data-station="${item.id}">${nameOf(item.id)}</button>`,
          num(a.arrived), num(a.served), percent(a.share), num(a.busy), num(a.shortage), cash(a.revenue)];
      }), "Все станции")}
  </details>`;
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
