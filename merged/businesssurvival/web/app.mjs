import {
  $,
  box,
  button,
  download,
  el,
  fail,
  options,
  params,
  read,
  ready,
  meter,
} from "./common.mjs";
import { age, difference, ranked, comparison } from "./model.mjs";
function svg(tag, attrs, text) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text != null) e.textContent = text;
  return e;
}
function plot(rows, year) {
  const end = rows.length - 1,
    x = (i) => 41 + (i * 358) / end,
    y = (n) => 220 - n * 2;
  const s = svg("svg", { viewBox: "0 0 420 260", "aria-hidden": true });
  for (let n = 0; n <= 100; n += 25) {
    s.append(
      svg("line", { x1: 41, x2: 399, y1: y(n), y2: y(n), stroke: "#b9cabc" }),
      svg("text", { x: 34, y: y(n) + 5, "text-anchor": "end" }, n),
    );
  }
  for (let i = 0; i <= end; i++)
    if (i === end || i === 0 || (i % Math.ceil(end / 6) === 0 && i < end - 1))
      s.append(svg("text", { x: x(i), y: 247, "text-anchor": "middle" }, i));
  s.append(
    svg("line", {
      x1: x(year),
      x2: x(year),
      y1: 12,
      y2: 221,
      stroke: "#263427",
      "stroke-dasharray": "3 3",
    }),
  );
  for (let i = 1; i <= 2; i++) {
    const color = i === 1 ? "#006253" : "#ad3a11";
    s.append(
      svg("polyline", {
        points: rows.map((r) => x(r[0]) + "," + y(r[i])).join(" "),
        stroke: color,
        "stroke-width": 3.6,
        fill: "none",
        "stroke-dasharray": i === 2 ? "8 4" : "none",
      }),
      svg("circle", {
        cx: x(year),
        cy: y(rows[year][i]),
        r: i === 1 ? 7 : 4,
        fill: color,
        stroke: "#fff",
      }),
    );
  }
  $("plot").replaceChildren(s);
}
async function main() {
  const [data, cfg] = await Promise.all(["survival", "settings"].map(read)),
    ed = $("edition"),
    group = $("group"),
    a = $("a"),
    b = $("b"),
    slider = $("years");
  const editions = Object.keys(data).sort((x, y) => parseInt(y) - parseInt(x));
  options(
    ed,
    editions.map((k) => [
      k,
      k.includes("entrants")
        ? "Statistics Canada · " + k
        : "ISED · " + k + " edition",
    ]),
    params.get("edition") || cfg.edition,
  );
  const current = () => data[ed.value][+group.value];
  function groups(id) {
    options(
      group,
      data[ed.value].map((g, i) => [i, g.label]),
      id,
    );
  }
  function names(first, second, year) {
    const series = current().series,
      keys = Object.keys(series);
    const defaults = cfg.examples[current().label] || keys;
    options(a, keys, first || defaults[0]);
    options(b, keys, second || defaults[1]);
    slider.max = series[a.value].length - 1;
    slider.value = age(year, +slider.max);
    $("jumps").replaceChildren(
      ...[
        ...new Set([...cfg.years.filter((y) => y <= +slider.max), +slider.max]),
      ].map((y) =>
        button(y + " yr", () => {
          slider.value = y;
          draw();
        }),
      ),
    );
    draw();
  }
  function draw() {
    const g = current(),
      s = g.series,
      i = +slider.value,
      study = g.label === "Industry",
      fmt = (v) => v.toFixed(study ? 0 : 1) + "%",
      x = s[a.value][i],
      y = s[b.value][i],
      rows = comparison(s, a.value, b.value);
    $("age").textContent = i + " years since entry · slide to change";
    slider.setAttribute("aria-valuetext", i + " years since entry");
    $("headline").textContent =
      i === 0
        ? "At the starting line"
        : "Still active after " + i + " year" + (i === 1 ? "" : "s");
    $("editionLabel").textContent =
      ed.selectedOptions[0].text + " / " + g.label;
    $("figures").replaceChildren(
      ...[a.value, b.value].map((n) => {
        const v = s[n][i],
          dots = el("div", null, "dots");
        dots.setAttribute("aria-hidden", "true");
        for (let j = 0; j < 100; j++)
          dots.append(el("i", null, j < Math.round(v) ? "on" : ""));
        return box(
          "div",
          "",
          el("h3", n),
          el("strong", fmt(v), "big"),
          dots,
          el("p", "About " + Math.round(v) + " of 100"),
        );
      }),
    );
    $("gap").textContent =
      a.value === b.value
        ? "Both selections show the same group."
        : x === y
          ? "The two groups have the same reported share."
          : (x > y ? a.value : b.value) +
            " had a survival rate " +
            difference(x, y) +
            " percentage points higher at year " +
            i +
            ".";
    $("key").replaceChildren(
      el("div", "━━  " + a.value),
      el("div", "╍╍  " + b.value),
    );
    plot(rows, i);
    $("source").href = g.source;
    $("scope").textContent = study
      ? "One group of firms that started in 2002. The study follows them for seven years."
      : "The edition year identifies the report. Rates average multiple starting years. Longer durations can include fewer groups.";
    $("ranking").replaceChildren(
      ...ranked(s, i).map(([n, v]) =>
        box("div", "rank", el("span", n), meter(v, 100), el("b", fmt(v))),
      ),
    );
    const t = $("values");
    t.replaceChildren();
    const head = t.createTHead().insertRow();
    for (const label of ["Years", a.value, b.value])
      head.append(el("th", label));
    const body = t.createTBody();
    for (const [j, u, v] of rows) {
      const r = body.insertRow();
      r.append(el("th", String(j)), el("td", fmt(u)), el("td", fmt(v)));
      if (i === j) r.className = "selected";
    }
    $("csv").onclick = () =>
      download("survival.csv", [
        [
          "edition",
          "breakdown",
          "years",
          a.value + " (%)",
          b.value + " (%)",
          "source",
        ],
        ...rows.map((r) => [ed.value, g.label, ...r, g.source]),
      ]);
  }
  ed.onchange = () => {
    groups(0);
    names(null, null, slider.value);
  };
  group.onchange = () => names(null, null, slider.value);
  $("industries").onclick = () => {
    ed.value = editions.find((k) => data[k][0].label === "Industry");
    ed.onchange();
    a.focus();
  };
  a.onchange = b.onchange = slider.oninput = draw;
  function openComparison(query) {
    const edition = query.get("edition") || cfg.edition;
    if (editions.includes(edition)) ed.value = edition;
    groups(query.get("group") || 0);
    names(query.get("a"), query.get("b"), query.get("years") ?? cfg.age);
  }
  openComparison(params);
  window.addEventListener("hashchange", () => {
    const query = new URLSearchParams(location.hash.slice(1));
    // Source and skip links are ordinary anchors, not chart selections.
    if (editions.includes(query.get("edition"))) openComparison(query);
  });
  ready(() => ({
    edition: ed.value,
    group: group.value,
    a: a.value,
    b: b.value,
    years: slider.value,
  }));
}
main().catch(fail);
