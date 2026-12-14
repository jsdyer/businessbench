// Accept familiar Canadian dollar amounts while rejecting ambiguous grouping.
export function amount(input) {
  const value = input.trim().replace(/^(?:CAD\s*)?\$?\s*/i, "");
  if (!/^(?:(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,3}(?:[ \u00a0\u202f]\d{3})+)(?:\.\d{0,2})?|\.\d{1,2})$/.test(value)) return NaN;
  const dollars = Number(value.replace(/[,\s]/g, ""));
  return dollars <= Number.MAX_SAFE_INTEGER / 100 ? dollars : NaN;
}

export function comparison(revenue, expenses, benchmark) {
  if (
    ![revenue, expenses].every(Number.isFinite) ||
    revenue <= 0 ||
    expenses < 0
  )
    return null;
  const margin = (100 * (revenue - expenses)) / revenue;
  const peer =
    benchmark.mean[2] === null || !benchmark.mean[0]
      ? null
      : (100 * benchmark.mean[2]) / benchmark.mean[0];
  if (!Number.isFinite(margin)) return null;
  return {
    margin,
    diff: peer === null ? null : margin - peer,
    outside: revenue < 30000 || revenue > 5000000,
  };
}
// Use the same vocabulary in the quick finder, directory and rent calculator.
export function industryText(text) {
  return text.toLowerCase().replace(/[-‐‑–]/g, " ")
    .replace(/\b(restuant|resturant|restaraunt|restuarant|restaurant)s?\b/g, "restaurant")
    .replace(/\bphotography\b/g, "photographic")
    .trim().replace(/\s+/g, " ");
}
export function industryMatches(code, text, terms) {
  // ISED calls limited-service restaurants “limited-service eating places”.
  const extra = code === "722512" ? " limited service restaurant fast food" : "";
  const haystack = industryText(text) + extra;
  return terms.every(term => haystack.includes(term));
}
export function matching(items, query) {
  const exact = query.trim().toLowerCase();
  const words = industryText(query);
  const terms = words.split(" ");
  const score = row => row.code === exact ? 0 : row.aliases.includes(exact) ? 1 :
    industryText(row.name) === words ? 2 : 3;
  return items.filter(({ code, name, aliases }) =>
    industryMatches(code, [code, name, ...aliases].join(" "), terms)
  ).sort((a,b) => score(a) - score(b));
}
export const money = (value) =>
  value === null
    ? "Unavailable"
    : new Intl.NumberFormat("en-CA", {
        style: "currency",
        currency: "CAD",
        maximumFractionDigits: 0,
      }).format(value);
export const pct = (value) =>
  value === null ? "Unavailable" : value.toFixed(1) + "%";

// Both bars use one zero line, including when either or both margins are negative.
export function marginScale(personal, peer) {
  const low = Math.min(0, personal, peer ?? 0);
  const high = Math.max(0, personal, peer ?? 0);
  const span = high - low || 1;
  return {
    zero: -low * 100 / span || 0,
    bars: [personal, peer].map(value => value === null ? null : ({
      start: (Math.min(value, 0) - low) * 100 / span,
      width: Math.abs(value) * 100 / span,
    })),
  };
}

export function gapText(local, national, caution) {
  if (![local, national].every(Number.isFinite))
    return "A margin comparison needs published revenue and profit for both groups.";
  const gap = Math.abs(local - national);
  const amount = gap < 0.1 ? "less than 0.1" : gap.toFixed(1);
  const unit = amount === "1.0" ? "point" : "points";
  const result = gap === 0 ? "The published figures give the same net margin." :
    `The regional net margin is ${amount} percentage ${unit} ${local > national ? "above" : "below"} the Canadian margin.`;
  return result + (caution ? " Use this comparison with caution. At least one estimate has quality grade E." : "");
}

// The published profit already includes rent. Only the difference changes profit.
export function rentScenario({rent, profit}, change) {
  if (![rent, profit].every(Number.isFinite) || rent < 0 ||
      !Number.isInteger(change) || change < -100 || change > 200) return null;
  const difference = rent * change / 100;
  return {difference, newRent: rent + difference, result: profit - difference,
          threshold: rent > 0 ? 100 * profit / rent : null};
}

// Dollars of net profit for each $100 in revenue. A missing estimate must
// remain distinguishable from a published zero or a loss.
export function perHundred(group) {
  const sales = group?.mean[0], profit = group?.mean[2];
  if (!(sales > 0) || !Number.isFinite(profit)) return null;
  return {value: 100 * profit / sales, caution: [group.q[0],group.q[2]].includes("E")};
}

export function industryGap(left,right) {
  const a=perHundred(left), b=perHundred(right);
  if(!a || !b) return "A comparison needs published revenue and profit for both industries.";
  const delta=a.value-b.value;
  const note=a.caution || b.caution ? " Use caution. At least one input has grade E." : "";
  if(!delta) return "Both groups show the same profit per $100 of revenue."+note;
  const gap=Math.abs(delta)<.01?"less than one cent":"$"+Math.abs(delta).toFixed(2);
  return "For every $100 in revenue, net profit in the first industry was "+
    (delta>0?"higher":"lower")+" by "+gap+"."+note;
}

// Parts may be supplied instead of the total. Compare integer cents so that
// inputs like 0.10 + 0.20 do not create a false mismatch.
export function expenseInputs({total = "", sales = "", operating = "", rent = ""}) {
  const cents = value => value.trim() === "" ? null : Math.round(100 * amount(value));
  let [sum, cost, op, lease] = [total, sales, operating, rent].map(cents);
  if ([sum, cost, op, lease].some(x => x !== null && !Number.isSafeInteger(x)))
    return {error: "Use nonnegative dollar amounts with up to two decimal places."};
  if (sum === null) {
    if (cost === null || op === null)
      return {error: "Enter total expenses, or enter both cost of sales and operating expenses."};
    sum = cost + op;
    if (!Number.isSafeInteger(sum)) return {error: "The combined expenses are too large."};
  }
  if (cost === null && op === null && lease === null) return {total: sum / 100};
  if (cost === null && op === null)
    return {error: "Add cost of sales or operating expenses to show where rent fits."};
  const derived = cost === null ? "cost of sales" : op === null ? "operating expenses"
    : total.trim() === "" ? "total expenses" : "";
  cost ??= sum - op;
  op ??= sum - cost;
  if (cost < 0 || op < 0 || cost + op !== sum)
    return {error: "Cost of sales plus operating expenses must equal total expenses. Leave one of those three amounts blank to calculate it."};
  if (lease !== null && lease > op)
    return {error: "Rent is already part of operating expenses and cannot exceed them."};
  return {total:sum/100, sales:cost/100, operating:op/100, rent:lease === null ? null : lease/100, derived};
}

export function marginDrivers(revenue, costs, group) {
  if (![revenue, costs.sales, costs.operating].every(Number.isFinite) || revenue <= 0) return null;
  const [base,,profit,sales,operating,rent] = group.mean;
  const benchmark = n => Number.isFinite(base) && base > 0 && Number.isFinite(n) ? 100 * n / base : null;
  const line = (value, peer, index) => {
    const personal = value === null ? null : 100 * value / revenue;
    const published = benchmark(peer);
    const caution = [group.q[0], group.q[index]].includes("E");
    return {personal, published, caution,
      effect: personal === null || published === null ? null : published - personal};
  };
  const goods = line(costs.sales, sales, 3);
  const overhead = line(costs.operating, operating, 4);
  const lease = line(costs.rent, rent, 5);
  const net = benchmark(profit);
  // The reported profit has its own rounding. Never add the rent subtotal.
  const gap = net === null ? null : 100 * (revenue - costs.total) / revenue - net;
  const residual = [net, goods.published, overhead.published].every(Number.isFinite)
    ? 100 - net - goods.published - overhead.published : null;
  return {goods, overhead, lease, residual, gap,
    caution: [0,2,3,4].some(i => group.q[i] === "E")};
}
