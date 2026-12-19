"use strict";

// Центры меток в процентах от схемы. Координаты не участвуют в расчёте.
const locations = [
  [30,35], [49,32], [68,40], [30,62], [55,67], [72,60], [44,12], [44,87],
  [10,16], [26,10], [64,13], [89,12], [12,39], [89,33], [10,63], [92,65],
  [13,86], [29,89], [63,84], [84,89]
];

function overview() {
  const [from, to] = bounds();
  const {stations} = run();
  return `<section class="explorer">
    <div class="map-area">
      <div class="city" role="group" aria-label="Условная карта. Выберите станцию">
        ${stations.map(s => {
          const [x,y] = locations[s.id - 1];
          return `<button class="marker ${s.type}" data-pin="${s.id}" style="left:${x}%;top:${y}%">
            <span><b>${s.id}</b>${icon("pump")}</span><i>${nameOf(s.id)}</i></button>`;
        }).join("")}
      </div>
      <div class="time-controls">
        <button id="play" class="primary round" aria-label="Воспроизвести" title="Показать изменение запасов">${icon("play")}</button>
        <output id="time" for="timebar"></output>
        <input type="range" id="timebar" min="${from}" max="${to}" value="${hour}" aria-label="Время наблюдения">
        <button id="prev-hour" aria-label="На час назад" title="На час назад">${icon("previous")}</button>
        <button id="next-hour" aria-label="На час вперёд" title="На час вперёд">${icon("next")}</button>
      </div>
      <small class="map-caption">Условная карта</small>
    </div>
    <div class="side-detail station-panel">
      <div class="inspector" id="inspector"></div>
      <button id="show-results">
        ${icon("compare")} <span>Итоги сети</span> ${icon("chevron")}
      </button>
      <div class="map-key">
        <span><i class="azs"></i>АЗС</span><span><i class="aazs"></i>ААЗС</span>
        <span class="alarm">Запас ≤ ${data.config.threshold} %</span>
      </div>
    </div>
  </section>`;
}

function showResults() {
  stop();
  const {stations} = run();
  const totals = aggregate(stations);
  const groups = ["azs","aazs"].map(type => byType(run(), type));
  $("#summaryTitle").textContent = `Итоги сети · ${period().toLowerCase()}`;
  $("#report").innerHTML = `<section class="score">
    <div class="top"><span>${modes[mode]}</span>
      <a href="#compare">Сравнить стратегии ${icon("arrow")}</a>
    </div>
    ${metrics([["Обслужено", percent(totals.share)], ["Выручка", millions(totals.revenue)],
      ["Загрузка мест", percent(totals.utilization)], ["Рейсы", num(shipping(run()).trips.length)]])}
    ${table(["Станции","Прибыло","Обслужено","Доля","Продано, л","Выручка"],
      [...groups,totals].map((s,i) => [["8 АЗС","12 ААЗС","Вся сеть"][i], num(s.arrived),
        num(s.served), percent(s.share), num(s.volume), cash(s.revenue)]), "Итоги обслуживания")}
  </section>
  <details><summary>Причины отказов и валовая прибыль</summary>
    ${table(["Показатель","АЗС","ААЗС","Вся сеть"], [
      ["Нет свободных мест", s => num(s.busy)], ["Не хватило топлива", s => num(s.shortage)],
      ["Загрузка мест", s => percent(s.utilization)], ["Валовая прибыль", s => cash(s.profit)]
    ].map(([label, f]) => [label, ...[...groups,totals].map(f)]), "Причины отказов")}
    <p>Валовая прибыль рассчитана при марже 5 ₽/л без учёта доставки.</p>
  </details>
  <details><summary>Оборот топлива</summary>${fuelTable(totals,[0,1,2,3])}</details>
  <details><summary>Выручка по дням, млн ₽</summary>
    ${bars(days.map(d => ["azs","aazs"].map(k => byType(run(),k,d).revenue/1e8)),["АЗС","ААЗС"],"млн ₽")}
  </details>`;
  if (!$("#results").open) {
    $("#results").showModal();
    $("#results").scrollTop = 0;
  }
}

function inspectStation() {
  const s = run().stations[stationId - 1];
  const totals = aggregate([s]);
  $("#inspector").innerHTML = `<a class="site-title" href="#stations" aria-label="Подробнее о ${nameOf(s.id)}">
      <span><strong>${nameOf(s.id)}</strong><small>${s.id <= 8 ? "Стационарная" : "Мини-станция"} · ${s.id <= 8 ? "8 мест" : "4 места"}</small></span>
      ${icon("chevron")}
    </a>
    <div class="reserve">
      <div class="gauge" aria-hidden="true"><svg viewBox="0 0 80 80">
        <circle cx="40" cy="40" r="35" />
        <circle class="arc" cx="40" cy="40" r="35" pathLength="100" stroke-dasharray="100" />
      </svg><b></b></div>
      <div><span>Топливо в баках</span><strong id="litres"></strong></div>
    </div>
    <div class="tank-list">${s.capacity.map((capacity,i) => capacity ? `<div data-tank="${i}">
      <div class="top"><b>${fuels[i]}</b><span></span></div>
      <div class="track"><div></div></div></div>` : "").join("")}</div>
    <details class="station-facts"><summary>${day ? "Итоги станции · " + period().toLowerCase() : "Итоги станции за 10 дней"}</summary>
      <dl class="site-stats">
        <dt>Обслужено</dt><dd>${num(totals.served)} из ${num(totals.arrived)}</dd>
        <dt>Загрузка мест</dt><dd>${percent(totals.utilization)}</dd>
        <dt>Продано</dt><dd>${num(totals.volume)} л</dd>
      </dl>
    </details>`;
  $$("[data-pin]").forEach(b => b.setAttribute("aria-pressed", +b.dataset.pin === stationId));
}

function updateMap() {
  const {stations} = run();
  const cutoff = data.config.threshold;
  const low = (s,i) => s.capacity[i] && 100*s.stock[hour][i] <= cutoff*s.capacity[i];
  $$("[data-pin]").forEach(b => {
    const s = stations[b.dataset.pin - 1];
    const warnings = fuels.filter((_,i) => low(s,i));
    b.classList.toggle("low", warnings.length > 0);
    b.title = nameOf(s.id) + (warnings.length ? " · Низкий запас " + warnings.join(", ") : "");
    b.setAttribute("aria-label", b.title);
  });
  const selected = stations[stationId - 1];
  const litres = sum(selected.stock[hour]);
  const fraction = 100 * litres / sum(selected.capacity);
  $(".arc").style.strokeDashoffset = 100 - fraction;
  $(".gauge b").textContent = num(fraction) + "%";
  $("#litres").textContent = num(litres) + " л";
  $("#litres").setAttribute("aria-label", num(litres) + " л, " + percent(fraction));
  $$("[data-tank]").forEach(el => {
    const i = +el.dataset.tank;
    const stock = selected.stock[hour][i];
    el.querySelector("span").innerHTML = `${num(stock)} <small>из ${num(selected.capacity[i])} л</small>`;
    el.querySelector(".track div").style.width = (100*stock/selected.capacity[i])+"%";
    el.classList.toggle("low", !!low(selected,i));
  });
}
