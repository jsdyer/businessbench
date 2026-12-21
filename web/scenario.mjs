import { amount, pct } from "./model.mjs";

// Work in cents until the final monthly average and the margin division.
function cents(value) {
  if (!Number.isFinite(value) || value < 0) return NaN;
  const rounded = Math.round(value * 100);
  return Number.isSafeInteger(rounded) ? rounded : NaN;
}

export function scenario(sales, expenses, trialSales, trialExpenses) {
  const [s, e, nextS, nextE] = [sales, expenses, trialSales, trialExpenses].map(cents);
  if (![s, e, nextS, nextE].every(Number.isFinite) || !s || !nextS) return null;
  const before = s - e, after = nextS - nextE, change = after - before;
  if (!Number.isSafeInteger(change)) return null;
  return {
    before: before / 100,
    after: after / 100,
    margin: 100 * before / s,
    nextMargin: 100 * after / nextS,
    annual: change / 100,
    monthly: change / 1200,
  };
}

// Both directions use the same original amount so one step undoes the other.
export function adjust(original, current, direction) {
  if (direction !== 1 && direction !== -1) return null;
  const step = Math.round(cents(original) / 20);
  const next = cents(current) + direction * step;
  if (!step || next < 0 || !Number.isSafeInteger(next)) return null;
  return next / 100;
}

const dollars = new Intl.NumberFormat("en-CA", {style:"currency", currency:"CAD", minimumFractionDigits:0});
const signed = new Intl.NumberFormat("en-CA", {style:"currency", currency:"CAD", signDisplay:"exceptZero"});
const entry = new Intl.NumberFormat("en-CA", {maximumFractionDigits:2});

function element(tag, text, className) {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (className) el.className = className;
  return el;
}

function action(label, run) {
  const button = element("button", label);
  button.type = "button";
  button.addEventListener("click", run);
  return button;
}

function field(name, label, original, refresh) {
  const line = element("div", "", "trial-field");
  const caption = element("label", label);
  const input = element("input");
  input.id = caption.htmlFor = "scenario-" + name;
  input.type = "text";
  input.inputMode = "decimal";
  input.autocomplete = "off";
  input.maxLength = 40;
  input.setAttribute("aria-describedby", "scenario-help");
  const reset = () => { input.value = entry.format(original); };
  reset();
  const value = () => amount(input.value);
  const buttons = [-1, 1].map(direction => {
    const step = action(direction === 1 ? "+5%" : "−5%", () => {
      const next = adjust(original, value(), direction);
      if (next === null) return;
      input.value = entry.format(next);
      refresh();
    });
    step.setAttribute("aria-label", (direction === 1 ? "Add" : "Subtract") + " 5% of original " + name);
    return step;
  });
  function validate() {
    const current = value();
    const ok = Number.isFinite(current) && (name !== "sales" || current > 0);
    input.setAttribute("aria-invalid", String(!ok));
    buttons.forEach((button, i) => {
      const next = adjust(original, current, i ? 1 : -1);
      button.disabled = next === null || (name === "sales" && next <= 0);
    });
    return ok;
  }
  line.append(caption, input, ...buttons);
  return {line, value, validate, reset};
}

export function updateScenario(sales, expenses) {
  const host = document.getElementById("scenario");
  if (!host) return;
  host.replaceChildren();
  host.hidden = !scenario(sales, expenses, sales, expenses);
  if (host.hidden) return;

  const panel = element("details");
  const summary = element("summary", "What if sales or costs change?");
  const help = element("p", "Edit annual amounts in CAD. Each tap adds or subtracts 5% of your original figure. Your comparison above stays the same.");
  help.id = "scenario-help";
  const revenue = field("sales", "Annual sales ($)", sales, render);
  const costs = field("expenses", "Annual expenses ($)", expenses, render);
  const result = element("div");
  result.id = "scenario-result";
  result.setAttribute("role", "status");
  result.setAttribute("aria-atomic", "true");
  const reset = action("Reset scenario", () => {
    revenue.reset();
    costs.reset();
    render();
  });
  reset.id = "scenario-reset";

  function row(label, text, featured) {
    const line = element("div", "", featured ? "trial-impact" : "");
    line.append(element("span", label), element("strong", text));
    return line;
  }
  function render() {
    const validRevenue = revenue.validate(), validCost = costs.validate();
    const trial = scenario(sales, expenses, revenue.value(), costs.value());
    if (!trial) {
      result.textContent = !validRevenue ? "Enter positive annual sales with up to two decimals."
        : !validCost ? "Enter annual expenses of zero or more with up to two decimals."
        : "The change is too large to show in cents.";
      return;
    }
    result.replaceChildren(
      row("Net margin", pct(trial.margin) + " → " + pct(trial.nextMargin)),
      row("Annual profit", dollars.format(trial.before) + " → " + dollars.format(trial.after)),
      row("Change per year", signed.format(trial.annual), true),
      row("Average per month", signed.format(trial.monthly), true),
    );
  }
  // Keep edits separate from the outer calculator's input and submit handlers.
  panel.addEventListener("input", event => {
    event.stopPropagation();
    render();
  });
  panel.addEventListener("keydown", event => {
    if (event.key === "Enter" && event.target.tagName === "INPUT") event.preventDefault();
  });
  panel.append(summary, help, revenue.line, costs.line, result,
    element("small", "The monthly change divides the annual profit change by 12."), reset);
  host.append(panel);
  render();
}
