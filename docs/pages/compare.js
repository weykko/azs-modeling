"use strict";

function compare() {
  const order = mode === "critical" ? ["critical", "periodic"] : ["periodic", "critical"];
  const scenarios = order.map(key => data.strategies[key]);
  const labels = order.map(key => modes[key]);
  const shippingStats = scenarios.map(s => shipping(s));
  const [a, b] = scenarios.map(s => aggregate(s.stations));
  const delta = a.share - b.share;
  const difference = (value, format = num) =>
    (value > 0 ? "+" : value < 0 ? "−" : "") + format(Math.abs(value));
  const metricRow = (label, first, second, fmt = num, diff = fmt) =>
    [label, fmt(first), fmt(second), difference(first - second, diff)];
  const headers = ["Показатель", ...labels, "Разница"];
  const [c, p] = shippingStats;
  const summary = delta === 0 ? "Доля обслуженных клиентов одинакова." :
    `${labels[0]} обслужено на ${num(Math.abs(a.served-b.served))} клиентов ${delta > 0 ? "больше" : "меньше"}.`;
  return `<div class="side-detail verdict"><h2>${summary}</h2>
    ${metrics([["Прибыло клиентов", num(a.arrived)], ["Разница в выручке", difference(a.revenue - b.revenue, millions)],
      ["Разница в рейсах", difference(c.trips.length - p.trips.length)]])}
    <p>Разница = «${labels[0]}» − «${labels[1]}»</p></div>
  <section class="comparison">
    <div class="comparisons">${[["Обслужено", percent(a.share), percent(b.share), a.share, b.share],
      ["Рейсы", num(c.trips.length), num(p.trips.length), c.trips.length, p.trips.length]].map(([name,x,y,u,v]) => {
      const scale = name === "Рейсы" ? Math.max(1,u,v) : 100;
      return `<div><h3>${name}</h3>${[x,y].map((text,i) => `<div class="pair ${order[i]}">
        <span>${labels[i]}</span><div class="track"><div style="width:${100*(i?v:u)/scale}%"></div></div>
        <b>${text}</b></div>`).join("")}</div>`;
    }).join("")}</div>
    <details><summary>По всей сети</summary>
    ${table(headers, [
      metricRow("Доля обслуженных", a.share, b.share, percent, v => num(v, 2) + " п. п."),
      metricRow("Загрузка мест", a.utilization, b.utilization, percent, v => num(v, 2) + " п. п."),
      metricRow("Обслужено", a.served, b.served), metricRow("Нет мест", a.busy, b.busy),
      metricRow("Нет топлива", a.shortage, b.shortage), metricRow("Продано, л", a.volume, b.volume),
      metricRow("Выручка", a.revenue, b.revenue, cash), metricRow("Валовая прибыль¹", a.profit, b.profit, cash),
      metricRow("Рейсы", c.trips.length, p.trips.length), metricRow("Две секции", c.two, p.two),
      metricRow("Три секции", c.three, p.three), metricRow("Пустые секции", c.empty, p.empty)
    ], "Сравнение по сети")}
    <p>¹ При марже 5 ₽/л. Для оценки чистой прибыли нужны закупочные цены, стоимость рейсов и другие расходы.</p></details>
  </section>
  ${["azs", "aazs"].map(key => {
    const [x, y] = scenarios.map(s => byType(s, key));
    return `<details><summary>${types[key]}</summary>${table(headers, [
      metricRow("Прибыло", x.arrived, y.arrived),
      metricRow("Обслужено", x.served, y.served),
      metricRow("Доля обслуженных", x.share, y.share, percent, v => num(v, 2) + " п. п."),
      metricRow("Выручка", x.revenue, y.revenue, cash),
    ], types[key])}</details>`;
  }).join("")}`;
}
