"use strict";

function supplies() {
  const total = shipping(run());
  const daily = days.map(d => shipping(run(), d));
  const twoLabel = "2 секции", threeLabel = "3 секции";
  return `<div class="side-detail delivery-total"><h2>${period()}</h2>
    ${metrics([["Рейсы", num(total.trips.length)], ["Заказано, л", num(total.loads * 6000)],
    ["Свободных секций", num(total.empty)]])}</div>
  <section>
    <h2>Рейсы по дням</h2>
    ${bars(daily.map(d => [d.two, d.three]), [twoLabel, threeLabel], "")}
    <details class="daily"><summary>Данные по дням</summary>
    ${table(["День", twoLabel, threeLabel, "Всего", "Заказано, л", "Получено, л"],
      daily.map((d, i) => [`<button class="link" data-day="${i+1}" aria-pressed="${day===i+1}">${i+1}</button>`,
        num(d.two), num(d.three), num(d.trips.length), num(d.loads * 6000),
        num(sum(aggregate(run().stations, i + 1).received))]), "Число рейсов за сутки")}
    <p>Рейс учитывается в день заказа. Доставка занимает ${data.config.delay} мин. Поставка на границе суток относится к следующему дню.</p></details>
  </section>
  <section>
    <div class="top"><h2>Журнал рейсов</h2>
      <select id="destination" aria-label="Пункт назначения"><option value="0">Все станции</option>
      ${run().stations.map(s => choice(s.id, nameOf(s.id))).join("")}</select></div>
    <p>В секции 6 000 л. Заказ учитывается в конце минуты.</p>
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
