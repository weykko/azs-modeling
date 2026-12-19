"use strict";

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
  openDetails("О модели", `<p>Задание 2025_А7. SimPy моделирует две копии сети на общем потоке за 10 суток. Координаты условные, время доставки задано отдельно. Меняется только правило снабжения. Зерно генератора — ${c.seed}.</p>
    <h3>Клиенты</h3><p>На каждую из 56 колонок приходится один источник заявок. Интервал — 0, 1 или 2 минуты. Объём — от 20 до 199 л. Марки равновероятны. За АИ-98 и ДТ едут на АЗС. Для АИ-92 и АИ-95 тип станции выбирается с вероятностью ½, затем случайно выбирается станция этого типа.</p>
    <p>На колонке два места. Время заправки — объём, делённый на ${c.rate} л/мин, без округления. Продажа учитывается в начале. Без свободного места или полного запрошенного объёма клиент уезжает.</p>
    <h3>Запасы и цены</h3>${table(["Марка", "АЗС, л", "ААЗС, л", "₽/л"], fuels.map((f,i) =>
      [f, num(stations[0].capacity[i]), stations[8].capacity[i] ? num(stations[8].capacity[i]) : "—", num(data.prices[i]/100,2)]), "Ёмкости и цены")}
    <p>Сначала баки полны. В задании указаны разные объёмы. Основной вариант следует разбивке по маркам. В параметрах можно выбрать 42 и 24 тыс. л на вид.</p>
    <h3>Поставки</h3><p>Менеджер проверяет остатки в конце минуты. По уровню заказ возможен при запасе не выше ${c.threshold} %, по времени — каждые ${c.interval} мин. Заказывается максимум целых секций по 6 000 л с учётом топлива в пути.</p>
    <p>Общий заказ сети распределяется по двух- и трёхсекционным машинам. Одна секция вмещает одну марку для одной станции. Через ${c.delay} мин все секции рейса сливаются целиком. Найм не ограничен.</p>
    <h3>Показатели</h3><p>Доля обслуживания — число заправившихся клиентов, делённое на все обращения за период. Загрузка мест — доля времени, в течение которого места у колонок заняты. Выручка равна сумме продаж по ценам из задания. Валовая прибыль условна и рассчитана при марже 5 ₽/л без логистики.</p>`);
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
    "Обе стратегии получат один поток заявок. Расчёт обычно занимает около 20 секунд." :
    "Здесь можно сравнить два набора ёмкостей. Для нового расчёта запустите start.bat или uv run python -m azs serve --open.";
  $(".primary[type=submit]").textContent = window.LOCAL_MODEL ? "Рассчитать" : "Применить";
}

let controller;
setup.onsubmit = async event => {
  event.preventDefault();
  const config = Object.fromEntries(new FormData(setup));
  for (const key of Object.keys(config)) if (key !== "capacity") config[key] = +config[key];
  if (window.LOCAL_MODEL) {
    controller = new AbortController();
    setup.setAttribute("aria-busy", "true");
    $("#status").textContent = "SimPy рассчитывает обе стратегии…";
    const fields = [...setup.elements];
    fields.forEach(field => field.disabled = true);
    try {
      const response = await fetch("/api/v1/simulations", {method: "POST",
        headers: {"Content-Type": "application/json"}, body: JSON.stringify(config),
        signal: controller.signal});
      if (!response.ok) {
        const messages = {
          422: "Проверьте значения в полях.",
          429: "Предыдущий расчёт ещё выполняется. Повторите через несколько секунд.",
          504: "Время расчёта истекло. Повторите запуск."
        };
        $("#status").textContent = messages[response.status] || "Сервер не смог выполнить расчёт.";
        return;
      }
      data = await response.json();
    } catch (error) {
      if (error.name !== "AbortError") $("#status").textContent =
        "Не удалось выполнить расчёт. Проверьте параметры и запущен ли локальный сервер.";
      return;
    } finally {
      setup.removeAttribute("aria-busy");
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
    "Нет топлива", "Загрузка мест, %", "Продано, л", "Выручка, ₽", "Валовая прибыль, ₽", "2 секции", "3 секции"]];
  const decimal = n => n.toFixed(2).replace(".", ",");
  for (const [key, strategy] of Object.entries(data.strategies)) {
    for (const d of [...days, 0]) {
      const trips = shipping(strategy, d);
      for (const type of Object.keys(types)) {
        const a = byType(strategy, type, d);
        rows.push([modes[key], d || "Итог", types[type], a.arrived, a.served, decimal(a.share), a.busy,
          a.shortage, decimal(a.utilization), a.volume, decimal(a.revenue/100), decimal(a.profit/100),
          ...(type === "all" ? [trips.two, trips.three] : ["", ""])]);
      }
    }
  }
  download("\uFEFF" + rows.map(r => r.join(";")).join("\r\n"), "csv", "text/csv;charset=utf-8");
}
