export const $ = (id) => document.getElementById(id);
export const num = (n) => n.toLocaleString("en-CA");
export function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
export function box(tag, cls, ...children) {
  const node = el(tag, null, cls);
  node.append(...children);
  return node;
}
export function link(text, url, cls) {
  const a = el("a", text, cls);
  a.href = url;
  return a;
}
export function button(text, run, cls) {
  const b = el("button", text, cls);
  b.type = "button";
  b.addEventListener("click", run);
  return b;
}
export function options(node, items, value) {
  node.replaceChildren(
    ...items.map((row) =>
      Array.isArray(row) ? new Option(row[1], row[0]) : new Option(row, row),
    ),
  );
  if ([...node.options].some((x) => x.value === String(value)))
    node.value = value;
}
export async function read(name) {
  const r = await fetch("./data/" + name + ".json", { credentials: "omit" });
  if (!r.ok) throw Error("Missing " + name);
  return r.json();
}
export const params = new URLSearchParams(location.hash.slice(1));
export function fail(e) {
  console.error(e);
  $("loading").hidden = false;
  $("loading").textContent =
    "The local data could not be loaded. Reload this page or use the original sources below.";
}
export function ready(state) {
  $("loading").hidden = true;
  $("work").hidden = false;
  $("print").onclick = () => window.print();
  $("share").onclick = async () => {
    const u = new URL(location.href);
    u.hash = new URLSearchParams(state()).toString();
    history.replaceState(null, "", u);
    try {
      await navigator.clipboard.writeText(u.href);
      $("shared").textContent = "Link copied.";
    } catch {
      $("shared").textContent = "Copy the link from your address bar.";
    }
  };
}
export function meter(value, max, cls = "") {
  const track = el("span", null, "track " + cls),
    bar = el("i");
  track.setAttribute("aria-hidden", "true");
  bar.style.width = (max > 0 ? (100 * value) / max : 0) + "%";
  track.append(bar);
  return track;
}
export function download(name, rows) {
  const text = rows
    .map((row) =>
      row
        .map(
          (v) =>
            '"' +
            String(
              typeof v === "string" && /^[=+@\-\t\r]/.test(v) ? "'" + v : v,
            ).replaceAll('"', '""') +
            '"',
        )
        .join(","),
    )
    .join("\r\n");
  const url = URL.createObjectURL(
    new Blob([text], { type: "text/csv;charset=utf-8" }),
  );
  const a = link("", url);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}
