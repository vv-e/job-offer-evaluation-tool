"use strict";

const fields = [
  ["Company_name", "Company name"], ["Role", "Employment type"],
  ["Base_pay", "Base salary"], ["Bonus", "Bonus"], ["Equity_value", "Equity value"],
  ["Remote_policy", "Remote policy"], ["Health_coverage", "Health coverage"],
  ["PTO_days", "Paid time off (days)"], ["Benefits_notes", "Benefits notes"],
  ["Growth_notes", "Growth notes"]
];
const labels = {
  full: "Full-time", part: "Part-time", remote: "Remote", hybrid: "Hybrid", onsite: "Onsite"
};
const maximum = 10;
const limitMessage = "You have saved 10 offers. An eleventh offer cannot be added.";
const form = document.querySelector("#offer-form");
const entryFields = document.querySelector("#entry-fields");
const list = document.querySelector("#offer-list");
const compare = document.querySelector("#compare");
const rank = document.querySelector("#rank");
const viewer = document.querySelector("#viewer");
const content = document.querySelector("#viewer-content");
const retry = document.querySelector("#retry");
const submit = document.querySelector("#save");
const numberFormat = new Intl.NumberFormat();
const dollarFormat = new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", maximumFractionDigits: 0
});
const selected = new Set();
let offers = [];
let loaded = false;
let saving = false;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function message(selector, text, error = false) {
  const node = document.querySelector(selector);
  node.textContent = text;
  node.classList.toggle("error", error);
}

function displayValue(key, value) {
  if (value == null || value === "") return "Unspecified";
  if (["Base_pay", "Bonus", "Equity_value"].includes(key)) return dollarFormat.format(value);
  if (typeof value === "number") return numberFormat.format(value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (key === "Role" || key === "Remote_policy") return labels[value] || value;
  return value;
}

function offerName(index) {
  return offers[index].Company_name || `Offer ${index + 1}`;
}

function showDialog(title, node) {
  document.querySelector("#viewer-title").textContent = title;
  content.replaceChildren(node);
  viewer.showModal();
}

function showOffer(index) {
  const details = element("dl", undefined, "detail-list");
  for (const [key, label] of fields) {
    const row = element("div", undefined, "detail-row");
    row.append(element("dt", label), element("dd", displayValue(key, offers[index][key])));
    details.append(row);
  }
  showDialog(offerName(index), details);
}

function showComparison() {
  const indices = [...selected].sort((a, b) => a - b);
  const table = element("table");
  const head = table.createTHead().insertRow();
  for (const title of ["Detail", ...indices.map(offerName)]) {
    const cell = element("th", title);
    cell.scope = "col";
    head.append(cell);
  }
  const body = table.createTBody();
  for (const [key, label] of fields) {
    const row = body.insertRow();
    const heading = element("th", label);
    heading.scope = "row";
    row.append(heading);
    for (const index of indices) {
      row.append(element("td", displayValue(key, offers[index][key])));
    }
  }
  const scroll = element("div", undefined, "table-wrap");
  scroll.tabIndex = 0;
  scroll.setAttribute("role", "region");
  scroll.setAttribute("aria-label", "Selected offers, side by side");
  scroll.append(table);
  showDialog("Compare offers", scroll);
}

function updateControls() {
  entryFields.disabled = !loaded || saving || offers.length >= maximum;
  compare.disabled = selected.size < 2;
  rank.disabled = selected.size < 2;
  compare.textContent = selected.size ? `Compare selected (${selected.size})` : "Compare selected";
  submit.textContent = saving ? "Saving…" : "Save offer";
}

function renderOffers() {
  document.querySelector("#offer-count").textContent = `${offers.length} of ${maximum} saved locally`;
  document.querySelector("#empty").hidden = offers.length !== 0;
  list.replaceChildren();
  offers.forEach((offer, index) => {
    const row = element("li", undefined, "offer-row");
    const pick = element("label", undefined, "pick");
    const checkbox = element("input");
    checkbox.type = "checkbox";
    checkbox.checked = selected.has(index);
    checkbox.setAttribute("aria-label", `Select ${offerName(index)} (offer ${index + 1}) for comparison`);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) selected.add(index);
      else selected.delete(index);
      updateControls();
    });
    pick.append(checkbox);
    const open = element("button", undefined, "offer-open");
    open.type = "button";
    open.setAttribute("aria-label", `View ${offerName(index)} (offer ${index + 1})`);
    open.addEventListener("click", () => showOffer(index));
    const summary = element("span");
    summary.append(element("span", offerName(index), "offer-name"));
    const meta = [];
    if (offer.Base_pay != null) meta.push(`Base ${displayValue("Base_pay", offer.Base_pay)}`);
    if (offer.Remote_policy) meta.push(displayValue("Remote_policy", offer.Remote_policy));
    if (meta.length) summary.append(element("span", meta.join(" · "), "offer-meta"));
    const arrow = element("span", "→", "open-arrow");
    arrow.setAttribute("aria-hidden", "true");
    open.append(summary, arrow);
    row.append(pick, open);
    list.append(row);
  });
  updateControls();
}

async function loadOffers() {
  retry.hidden = true;
  try {
    const response = await fetch("/api/offers", {cache: "no-store"});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Unable to load saved offers.");
    offers = data;
    loaded = true;
    renderOffers();
    message("#load-message", "");
    if (offers.length >= maximum) message("#form-message", limitMessage);
  } catch (error) {
    loaded = false;
    updateControls();
    message("#load-message", `Could not load the offer list. ${error.message}`, true);
    retry.hidden = false;
  }
}

function readForm() {
  const data = {};
  for (const [key] of fields) {
    const control = form.elements.namedItem(key);
    const value = control.value.trim();
    if (value === "") data[key] = null;
    else if (control.type === "number") {
      const number = control.valueAsNumber;
      if (!Number.isSafeInteger(number)) {
        control.setCustomValidity("Enter a whole number within the supported range.");
        control.reportValidity();
        return null;
      }
      data[key] = number;
    } else if (key === "Health_coverage") data[key] = value === "yes";
    else data[key] = value;
  }
  return data;
}

form.addEventListener("input", event => event.target.setCustomValidity(""));
form.addEventListener("submit", async event => {
  event.preventDefault();
  if (saving || !loaded || offers.length >= maximum) return;
  const data = readForm();
  if (!data) return;
  saving = true;
  updateControls();
  message("#form-message", "");
  try {
    const response = await fetch("/api/offers", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)
    });
    const result = await response.json();
    if (!response.ok) {
      if (response.status === 409) await loadOffers();
      throw new Error(result.error || "Unable to save this offer.");
    }
    form.reset();
    document.querySelector("#additional").open = false;
    message("#form-message", "Offer saved.");
    await loadOffers();
  } catch (error) {
    message("#form-message", error.message, true);
  } finally {
    saving = false;
    updateControls();
  }
});

retry.addEventListener("click", loadOffers);
compare.addEventListener("click", showComparison);
rank.addEventListener("click", () => {
  const query = new URLSearchParams({selected: "1"});
  for (const index of [...selected].sort((a, b) => a - b)) {
    query.append("offer", String(index + 1));
  }
  window.location.assign("/weights?" + query);
});
document.querySelector("#close").addEventListener("click", () => viewer.close());
loadOffers();


const renderOffersWithDeleteButtons = renderOffers;
renderOffers = function () {
  renderOffersWithDeleteButtons();
  offers.forEach((offer, index) => {
    const remove = element("button", "Delete", "secondary delete-offer");
    remove.type = "button";
    remove.setAttribute("aria-label", "Delete " + offerName(index));
    remove.addEventListener("click", async () => {
      const name = offerName(index);
      if (!window.confirm("Delete " + name + "? This cannot be undone.")) return;
      remove.disabled = true;
      try {
        const response = await fetch("/api/offers/" + index, {method: "DELETE"});
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || "Unable to delete this offer.");
        selected.clear();
        await loadOffers();
        message("#form-message", name + " deleted.");
      } catch (error) {
        remove.disabled = false;
        message("#form-message", error.message, true);
      }
    });
    list.children[index].append(remove);
  });
};

