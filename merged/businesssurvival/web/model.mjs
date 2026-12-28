export function age(raw, max) {
  const n = Number(raw);
  return Number.isInteger(n) ? Math.max(0, Math.min(n, max)) : 0;
}
export function difference(a, b) {
  return Math.abs(a - b).toFixed(1);
}
export function ranked(series, i) {
  return Object.entries(series)
    .map(([name, v]) => [name, v[i]])
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}
export function comparison(series, a, b) {
  return series[a].map((v, i) => [i, v, series[b][i]]);
}
