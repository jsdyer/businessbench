import {updateScenario} from "./scenario.mjs";
import {setupHistory} from "./rent-history.mjs";
import { overallExplanation, annualComparison, sizeGroups, sizeMatch, sizeExplanation, expenseInputs, marginDrivers, gapText, amount, comparison, marginScale, matching, money, pct } from "./model.mjs";
const $ = (selector) => document.querySelector(selector);
const root = document.body.dataset.root;
const menu = $("#site-toggle");
menu.hidden = false;
menu.addEventListener("click", () => menu.setAttribute("aria-expanded", menu.getAttribute("aria-expanded") !== "true"));
document.querySelector(".top").addEventListener("keydown", e => {
  if (e.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
    menu.setAttribute("aria-expanded", "false");
    menu.focus();
  }
});
for (const link of document.querySelectorAll("#site-nav a")) {
  const path = new URL(link.href).pathname;
  if (location.pathname === path || (path.endsWith("/") && location.pathname.startsWith(path))) {
    link.setAttribute("aria-current", location.pathname === path ? "page" : "location");
  }
}
const finder = $("#industry-find");
if (finder) {
  // Keep the shared dates and commitments below the public statement.
  // The profile and the example then have identical finder positions.
  window.addEventListener("DOMContentLoaded", () => {
    const notice = $("main cc-notice");
    if (notice) $(".report-links")?.after(notice);
  }, {once: true});
  let pending;
  let sequence = 0;
  const links = () => [...document.querySelectorAll("#industry-matches a")];
  function closeMatches() {
    sequence++;
    $("#find-status").textContent = "";
    $("#industry-matches").replaceChildren();
  }
  function dismiss() {
    finder.value = "";
    closeMatches();
    finder.focus();
  }
  $("#industry-matches").addEventListener("keydown", (event) => {
    if (event.key === "Escape") return dismiss();
    if (!["ArrowUp","ArrowDown"].includes(event.key)) return;
    event.preventDefault();
    const options = links();
    const next = options.indexOf(event.target) + (event.key === "ArrowUp" ? -1 : 1);
    (options[next] || finder).focus();
  });
  function choose() {
    if (!finder.value.trim()) {
      finder.focus();
      $("#find-status").textContent = "Try an industry name like restaurants or a code like 7225.";
      return;
    }
    const first = links()[0];
    if (first) first.click();
    else search(true);
  }
  $("#industry-go").addEventListener("click", choose);
  const lookup = $(".lookup");
  document.addEventListener("pointerdown", e => {
    if (!lookup.contains(e.target)) closeMatches();
  });
  document.addEventListener("focusin", e => {
    if (!lookup.contains(e.target)) closeMatches();
  });
  finder.addEventListener("focus", () => {
    if (finder.value.trim() && !links().length) search();
  });
  finder.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if (event.key === "Escape") return dismiss();
    const first = $("#industry-matches a");
    if (event.key === "Enter" || (first && event.key === "ArrowDown")) {
      event.preventDefault();
      if (event.key === "Enter") choose();
      else first.focus();
    }
  });
  finder.addEventListener("input", () => search());
  async function search(openFirst = false) {
    const request = ++sequence;
    const out = $("#industry-matches");
    const status = $("#find-status");
    out.replaceChildren();
    if (!finder.value.trim()) {
      status.textContent = "";
      return;
    }
    try {
      status.textContent = "Finding industries…";
      pending ??= fetch(root + "data/industries.json").then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      });
      const rows = matching(await pending, finder.value);
      if (request !== sequence) return;
      status.textContent = rows.length
        ? rows.length.toLocaleString() + (rows.length === 1 ? " match" : " matches") +
          (rows.length > 6 ? " · Top 6 shown" : "")
        : "No matching published industry. Try a broader industry name or NAICS code.";
      for (const row of rows.slice(0, 6)) {
        const li = document.createElement("li"),
          a = document.createElement("a");
        const region = $("#region");
        const area = region?.value || "00";
        a.href = root + "records/" + row.code + "/" + (area === "00" ? "" : "?area=" + area);
        a.textContent = row.name + " · " + row.code;
        if (area !== "00") {
          const scope = document.createElement("small");
          scope.textContent = row.areas?.includes(area)
            ? region.selectedOptions[0].text : "No regional figure · opens Canada";
          a.append(scope);
        }
        li.append(a);
        out.append(li);
      }
      if (rows.length > 6) {
        const li = document.createElement("li"), more = document.createElement("a");
        const params = new URLSearchParams({q: finder.value.trim()});
        if ($("#region").value !== "00") params.set("area", $("#region").value);
        more.href = root + "records/#" + params;
        more.textContent = "See all matches in the directory →";
        li.append(more);
        out.append(li);
      }
      if (openFirst && rows.length) links()[0].click();
    } catch {
      pending = null;
      if (request !== sequence) return;
      status.textContent =
        "Open all industry profiles below to browse the saved edition.";
    }
  }
}
const dataNode = $("#profile-data");
if (dataNode) {
  const { code, name, areas, geos, flow, places = {} } = JSON.parse(dataNode.textContent);
  const region = $("#region"),
    form = $("#compare");
  const url = new URL(location.href);
  if (Object.hasOwn(areas, url.searchParams.get("area")))
    region.value = url.searchParams.get("area");
  // Load only this sector and only when the comparison is opened.
  const lease = $("#lease");
  let loading, showHistory;
  async function showLease() {
    if (!lease.open) return;
    if (!showHistory) {
      $("#lease-loading").textContent = "Checking annual benchmarks…";
      try {
        loading ??= fetch(root + "data/rent-editions.json").then(response => {
          if (!response.ok) throw Error();
          return response.json();
        });
        const editions = await loading;
        showHistory ??= setupHistory(editions, geos, {root, inline:true});
        $("#lease-loading").textContent = "";
      } catch {
        loading = null;
        $("#lease-loading").textContent = "Annual figures are unavailable. Close and reopen to retry.";
        return;
      }
    }
    await showHistory({code, name}, region.value, new URLSearchParams(location.search).get("area"));
  }
  function openLease() {
    if (location.hash === "#lease") lease.open = true;
  }
  lease.addEventListener("toggle", showLease);
  window.addEventListener("hashchange", openLease);
  document.querySelector('a[href="#lease"]').addEventListener("click", () => {lease.open = true;});
  openLease();
  let comparing = false;
  function peerMargin(row) {
    return row.mean[2] === null || !row.mean[0] ? null : 100 * row.mean[2] / row.mean[0];
  }
  const sizeRows = [...document.querySelectorAll("#size-groups li")];
  function drawSizeGroups(row) {
    if (!sizeRows.length) return;
    const groups = sizeGroups(row);
    const scale = marginScale(...groups.map(g => g.margin));
    $("#size-groups").style.setProperty("--zero", scale.zero + "%");
    $("#size-region").textContent = geos[region.value];
    $("#size-overall strong").textContent = pct(peerMargin(row));
    $("#size-caution").hidden = ![row.q[0], row.q[2]].includes("E");
    const empty = !groups.some(g => g.sales !== null || g.profit !== null);
    $("#size-groups").hidden = empty;
    $("#size-empty").hidden = !empty;
    $("#size-canada").hidden = region.value === "00" || scale.bars.every(Boolean)
      || !sizeGroups(areas["00"]).some(g => g.margin !== null);
    $("#size-axis").hidden = empty;
    $("#size-find").hidden = empty;
    $("#size-axis").textContent = scale.bars.some(Boolean)
      ? "The vertical line marks zero. A loss extends left."
      : "ISED does not report enough detail to calculate margins by revenue here.";
    sizeRows.forEach((item, i) => {
      const group = groups[i];
      item.querySelector("[data-limits]").textContent = (group.range ?? "Range unavailable") + (group.withheld ? " · Mean outside range" : "");
      item.querySelector("[data-quartile]").textContent = money(group.sales);
      item.querySelector("[data-group-profit]").textContent = money(group.profit);
      item.querySelector("[data-group-margin]").textContent = pct(group.margin);
      const track = item.querySelector(".margin-track");
      track.hidden = !scale.bars[i];
      if (!track.hidden) {
        const bar = track.firstElementChild;
        bar.style.left = scale.bars[i].start + "%";
        bar.style.width = scale.bars[i].width + "%";
        bar.classList.toggle("loss", group.margin < 0);
      }
    });
  }
  $("#size-canada")?.addEventListener("click", () => {
    region.value = "00";
    region.dispatchEvent(new Event("change"));
  });
  function previewSize() {
    if (!sizeRows.length) return;
    const revenue = amount($("#revenue").value);
    const match = sizeMatch(sizeGroups(areas[region.value]), revenue);
    const preview = $("#size-preview");
    const note = sizeExplanation(match);
    preview.hidden = !note || !$("#size-result").hidden;
    preview.querySelector("span").textContent = preview.hidden ? "" : note;
    sizeRows.forEach((item, i) => {
      item.querySelector("[data-match]").hidden = i !== match.index;
    });
  }
  function showAnnualImpact(projection, group, revenue) {
    if (!projection) return;
    const result = $("#annual-impact");
    const dollars = new Intl.NumberFormat("en-CA", {style:"currency",currency:"CAD"});
    const heading = document.createElement("h4");
    heading.textContent = "At " + money(revenue) + " in annual sales";
    const scope = document.createElement("small");
    scope.textContent = geos[region.value] + " · " + group.range + " revenue group · " + pct(group.margin) + " net margin";
    result.append(heading, scope);
    for (const [label, value] of [
      ["Your net result", projection.actual],
      ["At your group’s margin", projection.scaled],
      ["Difference", projection.delta],
    ]) {
      const line = document.createElement("div");
      const figure = document.createElement("strong");
      figure.textContent = (label === "Difference" && value > 0 ? "+" : "") + dollars.format(value);
      line.append(label, figure);
      result.append(line);
    }
    const explanation = document.createElement("small");
    explanation.textContent = "This example applies the group’s unrounded margin to your sales. Your actual costs can differ.";
    result.append(explanation);
    result.hidden = false;
  }
  function drawMargins(result, row, revenue, total) {
    const personal = result.margin, peer = peerMargin(row);
    $("#answer").textContent = "Your margin is " + pct(personal) + ".";
    if (result.outside) {
      $("#answer").append(" Your revenue falls outside this publication’s $30,000 to $5 million range.");
    }
    const panel = $("#margin-bars");
    const bars = [["Your margin", personal]];
    if (sizeRows.length) {
      const match = sizeMatch(sizeGroups(areas[region.value]), revenue);
      const note = sizeExplanation(match, personal);
      if (note) {
        const detail = document.createElement("span");
        detail.id = "size-answer";
        detail.textContent = note;
        $("#answer").append(" ", detail);
      }
      showAnnualImpact(annualComparison(revenue, total, match), match.group, revenue);
      $("#size-result").hidden = match.status === "outside";
      if (match.group && match.group.margin !== null)
        bars.push(["Your revenue range", match.group.margin]);
    }
    bars.push([geos[region.value] + " benchmark · all sizes", peer]);
    const references = document.createElement("span");
    references.className = "references";
    for (const [label, value] of bars.slice(1)) {
      const item = document.createElement("span");
      const rate = document.createElement("b");
      rate.textContent = pct(value);
      item.append(label, rate);
      references.append(item);
    }
    if (peer !== null && [row.q[0], row.q[2]].includes("E")) {
      const caution = document.createElement("small");
      caution.textContent = "Grade E · use with caution";
      references.lastElementChild.append(caution);
    }
    $("#answer").append(references);
    const scale = marginScale(...bars.map(([, value]) => value));
    panel.style.setProperty("--zero", scale.zero + "%");
    for (const [i, [label, value]] of bars.entries()) {
      const text = document.createElement("div");
      text.className = "margin-label";
      const figure = document.createElement("strong");
      figure.textContent = pct(value);
      text.append(label, figure);
      panel.append(text);
      if (value === null) continue;
      const track = document.createElement("div"), bar = document.createElement("span");
      track.className = "margin-track";
      track.setAttribute("aria-hidden", "true");
      bar.style.left = scale.bars[i].start + "%";
      bar.style.width = scale.bars[i].width + "%";
      if (value < 0) bar.className = "loss";
      track.append(bar);
      panel.append(track);
    }
    const allSizes = document.createElement("p");
    allSizes.id = "all-sizes-gap";
    allSizes.textContent = overallExplanation(result.diff, [row.q[0], row.q[2]].includes("E"));
    panel.append(allSizes);
    const note = document.createElement("small");
    note.textContent = "The line marks zero. Each group’s margin divides mean net profit by mean revenue. Gaps use unrounded margins.";
    panel.append(note);
    panel.hidden = false;
  }
  function showDrivers(revenue, costs, group) {
    const drivers = marginDrivers(revenue, costs, group);
    if (!drivers) return;
    const dollars = (n, signed = false) => {
      if (n === null) return "Unavailable";
      const sign = Math.abs(n) < 0.005 ? "" : n < 0 ? "−" : signed ? "+" : "";
      return sign + "$" + Math.abs(n).toLocaleString("en-CA", {minimumFractionDigits:2,maximumFractionDigits:2});
    };
    $("#cost-scope").textContent = geos[region.value] + " · All revenue ranges · Each amount is per $100 of revenue. "
      + "Lower costs raise your margin relative to the benchmark."
      + (costs.derived ? " Calculated " + costs.derived + " from your other two entries." : "");
    const lines = $("#cost-lines");
    for (const [title, row, subtotal] of [
      ["Cost of sales", drivers.goods, false],
      ["Operating expenses", drivers.overhead, false],
      ["Rent included above", drivers.lease, true],
    ]) {
      const line = document.createElement("div");
      line.className = subtotal ? "driver subtotal" : "driver";
      const name = document.createElement("strong");
      name.textContent = title;
      const effect = document.createElement("b");
      effect.textContent = subtotal ? "Subtotal only" : dollars(row.effect, true);
      const amounts = document.createElement("span");
      amounts.textContent = "You " + (row.personal === null ? "· not entered" : dollars(row.personal))
        + " · Benchmark " + dollars(row.published)
        + (row.caution ? " · Grade E, use caution" : "");
      line.append(name, effect, amounts);
      lines.append(line);
    }
    const summary = $("#cost-balance");
    summary.textContent = drivers.residual === null
      ? "A benchmark input is unavailable. The missing contribution and balance cannot be calculated."
      : "Benchmark balance " + dollars(drivers.residual, true)
        + ". Including this balance, your profit gap is " + dollars(drivers.gap, true) + " per $100.";
    $("#cost-warning").textContent = drivers.caution
      ? "Use caution. A benchmark cost, revenue or profit figure has quality grade E." : "";
    $("#cost-breakdown").hidden = false;
  }
  function clearResult(keepScenario = false) {
    if (!keepScenario) updateScenario();
    $("#answer").textContent = "";
    $("#annual-impact").hidden = true;
    $("#annual-impact").replaceChildren();
    $("#margin-bars").hidden = true;
    $("#margin-bars").replaceChildren();
    $("#cost-breakdown").hidden = true;
    if (sizeRows.length) {
      $("#size-result").hidden = true;
      $("#size-preview").hidden = true;
      $("#size-preview span").textContent = "";
      for (const item of sizeRows) item.querySelector("[data-match]").hidden = true;
    }
    for (const selector of ["#cost-lines", "#cost-scope", "#cost-balance", "#cost-warning"])
      $(selector).replaceChildren();
  }
  function recalculate(submitted = false, keepScenario = false) {
    clearResult(keepScenario);
    if (!form.checkValidity()) return;
    const revenue = amount($("#revenue").value);
    const raw = {
      total: $("#expenses").value, sales: $("#cost-sales").value,
      operating: $("#operating").value, rent: $("#rent-subtotal").value,
    };
    const costs = expenseInputs(raw);
    if (costs.error) {
      // Clearing a previously valid comparison also clears the stale result.
      if (submitted || Object.values(raw).some(value => value.trim())) $("#answer").textContent = costs.error;
      return;
    }
    const result = comparison(revenue, costs.total, areas[region.value]);
    if (!result) {
      $("#answer").textContent =
        "Enter positive revenue and expenses of zero or more. Try $120,000.50 or 120000.50.";
      return;
    }
    drawMargins(result, areas[region.value], revenue, costs.total);
    if (!keepScenario) updateScenario(revenue, costs.total);
    showDrivers(revenue, costs, areas[region.value]);
  }
  function updateRevenueChart(area) {
    const view = flow[area];
    const span = view.high - view.low;
    const zero = -100 * view.low / span;
    const money100 = value => value === null ? "Unavailable" :
      (value < 0 ? "−" : "") + "$" + Math.abs(value).toLocaleString("en-CA", {
        minimumFractionDigits: 2, maximumFractionDigits: 2
      });
    const figure = $("#revenue-chart");
    figure.style.setProperty("--zero", zero + "%");
    figure.querySelector("[data-flow-region]").textContent = geos[area];
    figure.querySelector("[data-flow-low]").textContent = money(view.low);
    figure.querySelector("[data-flow-high]").textContent = money(view.high);
    figure.querySelector("#flow-key").hidden = area === "00";
    for (const row of figure.querySelectorAll("[data-flow-row]")) {
      const i = Number(row.dataset.flowRow);
      const value = view.values[i];
      const change = 100 * (value ?? 0) / span;
      const bar = row.querySelector(".flow-bar");
      bar.style.left = (zero + Math.min(0, change)) + "%";
      bar.style.width = Math.abs(change) + "%";
      row.querySelector("[data-flow-value]").textContent = money100(value);
      const grade = cohort => [cohort.q[0], cohort.q[Number(row.dataset.meanIndex)]].includes("E");
      row.querySelector("[data-flow-caution]").hidden = value === null || !grade(areas[area]);
      const benchmark = flow["00"].values[i];
      const reference = row.querySelector(".flow-reference");
      reference.hidden = area === "00" || benchmark === null;
      if (!reference.hidden) reference.style.left = (100 * (benchmark - view.low) / span) + "%";
      const baseline = row.querySelector("[data-flow-baseline]");
      baseline.hidden = area === "00";
      baseline.textContent = "Canada " + money100(benchmark) +
        (benchmark !== null && grade(areas["00"]) ? " · Use with caution" : "");
    }
  }
  function update() {
    showLease();
    $("#calc-place").textContent = geos[region.value];
    if ($("#outcome-jump")) $("#outcome-jump").href = "../../?books="+code+"."+region.value+".guess#books";
    const choice = places[region.value];
    if ($("#local-counts")) {
      $("#local-counts").hidden = $("#places-jump").hidden = !choice;
      if (choice) {
        $("#place-link").href = choice.url;
        $("#place-link").textContent = choice.title;
      }
    }
    const requested = new URL(location.href).searchParams.get("area");
    $("#area-fallback").hidden = !requested || Object.hasOwn(areas, requested);
    $("#area-fallback").textContent = $("#area-fallback").hidden ? "" :
      "This industry has no published benchmark for the requested region. Showing Canada.";
    const area = region.value;
    for (const shortcut of document.querySelectorAll("[data-code-link]")) {
      shortcut.href = root + "records/" + shortcut.dataset.codeLink + "/" + (area === "00" ? "" : "?area=" + area);
    }
    for (const link of document.querySelectorAll(".all-industries, #site-nav a[href*='records/']")) {
      link.href = root + "records/" + (area === "00" ? "" : "#area=" + area);
    }
    if (finder?.value.trim() && $(".lookup").contains(document.activeElement)) {
      finder.dispatchEvent(new Event("input"));
    }
    const pair = new URL($("#compare-industries").href);
    pair.searchParams.set("area",region.value);
    for (const link of document.querySelectorAll('.top nav a[href*="compare/"],#compare-industries')) {
      link.href = pair.href;
    }
    const rent = new URL($("#rent-link").href);
    rent.searchParams.set("area", region.value);
    $("#rent-link").href = rent.href;
    rent.hash = 'rent-history';
    $("#past-rent").href = rent.href;
    updateRevenueChart(region.value);
    const row = areas[region.value];
    $("#cohort").textContent =
      row.n.toLocaleString() + " businesses · " + geos[region.value];
    for (const item of document.querySelectorAll("[data-money]"))
      item.textContent = money(row.mean[Number(item.dataset.money)]);
    for (const item of document.querySelectorAll("[data-quality]"))
      item.textContent = row.q[Number(item.dataset.quality)] || "—";
    $("#profit-share").textContent = pct(row.profitable);
    const peer = peerMargin(row);
    $("#headline-margin").textContent = $("#margin").textContent = pct(peer);
    $("#margin-warning").hidden = peer === null || ![row.q[0],row.q[2]].includes("E");
    drawSizeGroups(row);
    const citation = $("#cite-benchmark");
    const link = citation.querySelector("[data-cite-link]");
    citation.querySelector("[data-cite-area]").textContent = geos[region.value];
    citation.querySelector("[data-cite-count]").textContent = row.n.toLocaleString("en-CA");
    citation.querySelector("[data-cite-revenue]").textContent = money(row.mean[0]);
    citation.querySelector("[data-cite-quality]").textContent = row.q[0]
      ? " Revenue quality grade " + row.q[0] + "." + (row.q[0] === "E" ? " Use with caution." : "")
      : "";
    const record = new URL(link.dataset.record);
    if (region.value !== "00") record.searchParams.set("area", region.value);
    link.textContent = record.href;
    $(".print-source span").textContent = record.href;
    const comparison = $("#national-comparison");
    comparison.hidden = $("#national-jump").hidden = region.value === "00";
    if (!comparison.hidden) {
      $("#selected-name").textContent = geos[region.value];
      $('[data-local="revenue"]').textContent = money(row.mean[0]);
      $('[data-local="margin"]').textContent = pct(peer);
      $('[data-local="profitable"]').textContent = pct(row.profitable);
      const national = areas["00"];
      const caution = [row, national].some(r => [r.q[0], r.q[2]].includes("E"));
      $("#margin-gap").textContent = gapText(peer, peerMargin(national), caution);
      $("#region-link").href = record.href + "#financial-profile";
    }
    citation.querySelector('[role="status"]').textContent = "";
    // Changing the comparison region leaves the private trial amounts alone.
    if (comparing) recalculate(false, true);
    previewSize();
  }
  $("#print-profile").addEventListener("click", () => window.print());
  region.addEventListener("change", () => {
    const next = new URL(location.href);
    if (region.value === "00") next.searchParams.delete("area");
    else next.searchParams.set("area", region.value);
    history.replaceState(null, "", next);
    update();
  });
  const margins = $("#regional-margins");
  function openMargins() {
    if (margins && location.hash === "#regional-margins") margins.open = true;
  }
  openMargins();
  window.addEventListener("hashchange", openMargins);
  document.querySelector('a[href="#regional-margins"]')?.addEventListener("click", () => {
    margins.open = true;
  });
  margins?.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-region]");
    if (!button) return;
    region.value = button.dataset.region;
    region.dispatchEvent(new Event("change"));
    history.replaceState(null, "", location.pathname + location.search + "#financial-profile");
    region.focus({ preventScroll: true });
    $("#financial-profile").scrollIntoView();
  });
  const inputs = [...form.querySelectorAll("input")];
  const demoButton = $("#try-example");
  const exampleFields = new Set();
  function demoState() {
    demoButton.hidden = inputs.some(input => input.value.trim());
    const tip = $("#demo-label");
    tip.hidden = !exampleFields.size;
    if (exampleFields.size === 2) tip.textContent = "Example amounts · Edit both figures to try your own.";
    if (exampleFields.size === 1) tip.textContent = exampleFields.has("revenue")
      ? "Revenue still uses the example amount." : "Expenses still use the example amount.";
  }
  demoButton.addEventListener("click", () => {
    if (inputs.some(input => input.value.trim())) return;
    $("#revenue").value = "120,000";
    $("#expenses").value = "84,000";
    exampleFields.add("revenue");
    exampleFields.add("expenses");
    demoState();
    form.requestSubmit();
    $("#answer").scrollIntoView({block:"center"});
  });
  form.addEventListener("reset", () => {
    $("#history-reset").click();
    comparing = false;
    exampleFields.clear();
    $("#demo-label").hidden = true;
    demoButton.hidden = false;
    clearResult();
  });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    comparing = true;
    recalculate(true);
    if ($("#answer").textContent && $("#answer").getBoundingClientRect().bottom > innerHeight) {
      $("#answer").scrollIntoView({block: "center"});
    }
    previewSize();
  });
  form.addEventListener("input", (event) => {
    exampleFields.delete(event.target.id);
    demoState();
    if (comparing) recalculate();
    previewSize();
  });
  function restoreRegion() {
    const area = new URL(location.href).searchParams.get("area");
    region.value = Object.hasOwn(areas, area) ? area : "00";
    update();
  }
  window.addEventListener("popstate", restoreRegion);
  window.addEventListener("pageshow", () => {
    demoButton.hidden = inputs.some(input => input.value.trim());
    restoreRegion();
  });
  update();
}

if (document.querySelector('#books')) {
  import('./books.mjs').then(m => m.mount()).catch(() => {
    document.querySelector('#book-fallback').hidden = false;
    document.querySelector('#book-tools').hidden = true;
  });
}
