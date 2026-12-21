import { industryMatches, industryText } from "./model.mjs";

// The directory itself supplies the available sectors, including ranges such
// as 31-33. Shorter NAICS categories and detailed industries can overlap.
export function inSector(code, sector) {
  if (!sector) return true;
  const [start, end = start] = sector.split("-");
  const prefix = code.slice(0, 2);
  return prefix >= start && prefix <= end;
}

export function findProfiles(rows, query, sector, area) {
  const terms = industryText(query).split(" ");
  const candidates = rows.filter(({ code, search }) =>
    inSector(code, sector) &&
    (!terms[0] || industryMatches(code, search, terms))
  );
  // Before the visitor switches region, show how many results it would have.
  const coverage = new Map();
  for (const { areas } of candidates) {
    for (const key of Object.keys(areas)) coverage.set(key, (coverage.get(key) || 0) + 1);
  }
  const matches = candidates.filter(({ areas }) => Object.hasOwn(areas, area));
  // Match both published codes and six-digit aliases before their subgroups.
  const exact = /^\d+(?:-\d+)?$/.test(query)
    ? matches.find(row => row.code === query || row.search.split(" ").includes(query))
    : null;
  return { matches, exact, coverage };
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function setupDirectory() {
  const input = document.querySelector("#directory-filter");
  const controls = input.parentElement;
  controls.classList.add("directory-controls");
  const count = document.querySelector("#directory-count");
  const list = document.querySelector(".directory");
  const geos = JSON.parse(document.querySelector("#directory-geos").textContent);
  const rows = [...list.querySelectorAll("[data-code]")].map(node => {
    const { code, search, areas } = node.dataset;
    const link = node.querySelector("a");
    const note = node.querySelector("small");
    return { code, search, areas: JSON.parse(areas), node, link, note };
  });

  const search = element("div", "", "directory-query");
  search.append(controls.querySelector("label"), input);
  controls.append(search);
  function select(id, title) {
    const field = element("div");
    const label = element("label", title);
    const menu = element("select");
    label.htmlFor = menu.id = id;
    field.append(label, menu);
    controls.append(field);
    return menu;
  }
  const sector = select("directory-sector", "Sector");
  sector.add(new Option("All sectors", ""));
  for (const { code, link } of rows) {
    if (/^\d{2}(-\d{2})?$/.test(code))
      sector.add(new Option(link.textContent, code));
  }

  const area = select("directory-region", "Benchmark region");
  area.add(new Option(geos["00"], "00"));
  for (const [key, name] of Object.entries(geos).sort((a, b) => a[1].localeCompare(b[1]))) {
    if (key !== "00" && rows.some(row => Object.hasOwn(row.areas, key)))
      area.add(new Option(name, key));
  }

  const tools = element("div", "", "directory-tools");
  const reset = element("button", "Clear filters");
  const jump = element("select");
  jump.setAttribute("aria-label", "Jump to an industry by first letter");
  tools.append(count, jump, reset);
  const empty = element("div", "", "directory-empty");
  const advice = element("p");
  const canada = element("button", "Search across Canada");
  empty.append(advice, canada);
  controls.after(tools, empty);

  const back = element("button", "↑  Filters", "directory-back");
  back.hidden = true;
  list.after(back);
  back.addEventListener("click", () => {
    controls.scrollIntoView({ block: "center" });
    input.focus({ preventScroll: true });
  });
  new IntersectionObserver(([entry]) => {
    back.hidden = entry.boundingClientRect.bottom >= 0;
  }).observe(controls);

  let pinned, lastArea;
  const initials = new Map();
  function update() {
    const q = input.value.trim();
    const region = area.value;
    const { matches, exact, coverage } = findProfiles(rows, q, sector.value, region);
    for (const option of area.options) {
      const n = coverage.get(option.value) || 0;
      const total = n.toLocaleString("en-CA") + (n === 1 ? " profile" : " profiles");
      option.text = geos[option.value] + (option.selected ? "" : " · " + total);
    }
    if (pinned !== exact) {
      if (pinned) list.append(...rows.map(row => row.node));
      if (exact) list.prepend(exact.node);
      pinned = exact;
    }

    const visible = new Set(matches);
    initials.clear();
    if (exact) initials.set(exact.link.textContent[0], exact.link);
    for (const row of rows) {
      const { node, link, areas, note, code } = row;
      const hide = !visible.has(row);
      if (node.hidden !== hide) node.hidden = hide;
      if (lastArea !== region) {
        const n = areas[region];
        if (n !== undefined) {
          link.setAttribute("href", "./" + code + "/" + (region === "00" ? "" : "?area=" + region));
          const total = n.toLocaleString("en-CA") + (n === 1 ? " business" : " businesses");
          note.replaceChildren(element("span", "NAICS " + code), total + " · " + geos[region]);
        }
      }
      if (!hide && !initials.has(link.textContent[0])) initials.set(link.textContent[0], link);
    }
    lastArea = region;
    jump.replaceChildren(new Option("Jump to A–Z", ""));
    for (const letter of [...initials.keys()].sort()) jump.add(new Option(letter, letter));
    jump.hidden = initials.size < 2;
    reset.hidden = !q && !sector.value && region === "00";
    const size = matches.length;
    count.textContent = size.toLocaleString("en-CA") + (size === 1 ? " profile" : " profiles") +
      " · " + geos[region];
    empty.hidden = size > 0;
    if (!size) {
      canada.hidden = region === "00" || !coverage.get("00");
      advice.textContent = canada.hidden
        ? "Try a shorter industry name, a different NAICS code or a broader sector."
        : "There’s a Canadian benchmark for this search, but none for " + geos[region] + ".";
    }
  }

  function readFilters() {
    const params = new URLSearchParams(location.hash.slice(1));
    input.value = params.get("q") || "";
    sector.value = params.get("sector") || "";
    area.value = params.get("area") || "00";
    if (sector.selectedIndex < 0) sector.value = "";
    if (area.selectedIndex < 0) area.value = "00";
    update();
  }
  function apply() {
    update();
    const params = new URLSearchParams();
    if (input.value.trim()) params.set("q", input.value.trim());
    if (sector.value) params.set("sector", sector.value);
    if (area.value !== "00") params.set("area", area.value);
    const url = new URL(location.href);
    url.hash = params.toString();
    history.replaceState(null, "", url);
  }

  jump.addEventListener("change", () => {
    const target = initials.get(jump.value);
    jump.value = "";
    if (!target) return;
    target.scrollIntoView({ block: "center" });
    target.focus({ preventScroll: true });
  });
  reset.addEventListener("click", () => {
    input.value = sector.value = "";
    area.value = "00";
    apply();
    input.focus();
  });
  canada.addEventListener("click", () => {
    area.value = "00";
    apply();
    area.focus();
  });
  input.addEventListener("input", apply);
  area.addEventListener("change", apply);
  sector.addEventListener("change", apply);
  window.addEventListener("hashchange", readFilters);
  readFilters();
}

if (typeof document !== "undefined" && document.querySelector("#directory-geos")) setupDirectory();
