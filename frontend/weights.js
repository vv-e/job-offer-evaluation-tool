"use strict";

const query = new URLSearchParams(location.search);
const onLocalServer = location.pathname === "/weights";
const librarySelection = onLocalServer && query.get("selected") === "1";
const apiURL = onLocalServer ? "/api/compare" : "http://localhost:8000/api/compare";
const offerStorage = "jobOfferComparisonOffers";
const weightStorage = "jobOfferPriorityWeights";
const clientIdKey = "jobOfferBrowserClientId";
function getOfferClientId() {
  let value = localStorage.getItem(clientIdKey);
  if (!/^[a-f0-9]{32}$/.test(value || "")) {
    const bytes = new Uint8Array(16);
    if (window.crypto?.getRandomValues) window.crypto.getRandomValues(bytes);
    else bytes.forEach((_, index) => { bytes[index] = Math.floor(Math.random() * 256); });
    value = Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
    localStorage.setItem(clientIdKey, value);
  }
  return value;
}
const offerRequestHeaders = {"X-Offer-Client-ID": getOfferClientId()};
const defaults = {Base_pay: 40, Bonus: 15, Health_coverage: 15, PTO_days: 10, Role: 10, Remote_policy: 10};
const labels = {
  Base_pay: "Base salary", Bonus: "Annual bonus", Health_coverage: "Health coverage",
  PTO_days: "PTO days", Role: "Role type", Remote_policy: "Remote policy"
};
const $ = id => document.getElementById(id);
const dollars = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD", maximumFractionDigits: 0});
const money = value => value == null ? "—" : dollars.format(value);
const roleName = value => ({full: "Full-time", part: "Part-time"}[value] || "Unspecified");
const remoteName = value => ({onsite: "On-site", hybrid: "Hybrid", remote: "Fully remote"}[value] || "Unspecified");
const benefitsName = value => ({excellent: "Excellent", good: "Good", basic: "Basic", none: "Not offered"}[value] || "Unspecified");

function stored(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}

function validWeights(values) {
  return values && Object.keys(values).length === Object.keys(defaults).length &&
    Object.keys(defaults).every(key => Number.isFinite(values[key]) && values[key] >= 0) &&
    Object.values(values).reduce((sum, value) => sum + value, 0) === 100;
}

const previousWeights = stored(weightStorage, null);
let weights = validWeights(previousWeights) ? previousWeights : {...defaults};
let offers = [];
let editingId = null;
let results = [];
let comparisonMode = "preview";
let newestRequest = 0;
let descending = true;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function status(text, type = "") {
  $("status").textContent = text;
  $("status").className = type;
}

function weightMessage(text, type = "") {
  $("weightMessage").textContent = text;
  $("weightMessage").className = type;
}

function displayName(offer) {
  return offer.Company_name?.trim() || "Offer " + offer.libraryNumber;
}

function offerFromForm() {
  const form = new FormData($("offerForm"));
  const numeric = key => form.get(key) === "" ? null : Number(form.get(key));
  return {
    id: editingId || crypto.randomUUID(), Company_name: form.get("Company_name").trim(),
    Base_pay: numeric("Base_pay"), Bonus: numeric("Bonus"), equity: numeric("equity"),
    PTO_days: numeric("PTO_days"), Role: form.get("Role"), Remote_policy: form.get("Remote_policy"),
    Health_coverage: form.get("benefits_level") !== "none", benefits_level: form.get("benefits_level")
  };
}

function resetForm() {
  editingId = null;
  $("offerForm").reset();
  $("saveOfferButton").textContent = "Add / Update Offer";
}

function switchView(view) {
  document.body.classList.toggle("show-results", view === "results");
  for (const node of document.querySelectorAll(".mobile-nav [data-view]")) {
    node.classList.toggle("active", node.dataset.view === view);
  }
}

function editOffer(offer) {
  editingId = offer.id;
  const form = $("offerForm");
  for (const key of ["Company_name", "Base_pay", "Bonus", "Role", "Remote_policy", "PTO_days", "equity", "benefits_level"]) {
    form.elements.namedItem(key).value = offer[key] ?? "";
  }
  $("saveOfferButton").textContent = "Update Offer";
  switchView("offers");
}

function persistOffers() {
  // The form and its browser storage belong only to the standalone comparison workspace.
  localStorage.setItem(offerStorage, JSON.stringify(offers));
  renderOfferList();
}

function renderOfferList() {
  const root = $("offerList");
  root.replaceChildren();
  for (const offer of offers) {
    const row = element("div", undefined, "offer-chip");
    const name = element("span");
    name.append(element("strong", displayName(offer)), " · " + roleName(offer.Role));
    const actions = element("span");
    const edit = element("button", "Edit");
    const remove = element("button", "Remove");
    edit.type = remove.type = "button";
    edit.dataset.edit = remove.dataset.remove = offer.id;
    edit.addEventListener("click", () => editOffer(offer));
    remove.setAttribute("aria-label", "Remove " + displayName(offer));
    remove.addEventListener("click", () => {
      offers = offers.filter(item => item !== offer);
      if (editingId === offer.id) resetForm();
      persistOffers();
      refreshComparison();
    });
    actions.append(edit, " ", remove);
    row.append(name, actions);
    root.append(row);
  }
}

const rows = [
  ["Base salary (annual)", offer => money(offer.Base_pay)],
  ["Annual bonus (target)", offer => money(offer.Bonus)],
  ["Equity (estimated annual value)", offer => money(offer.Equity_value ?? offer.equity)],
  ["Health coverage", offer => offer.Health_coverage == null ? "Unspecified" : offer.Health_coverage ? "Yes" : "No"],
  ["PTO days", offer => offer.PTO_days == null ? "Unspecified" : offer.PTO_days + " days"],
  ["Remote policy", offer => remoteName(offer.Remote_policy)],
  ["Role type", offer => roleName(offer.Role)]
];
if (librarySelection) {
  rows.push(["Benefits notes", offer => offer.Benefits_notes || "Unspecified"]);
  rows.push(["Growth notes", offer => offer.Growth_notes || "Unspecified"]);
} else {
  rows.push(["Benefits package", offer => benefitsName(offer.benefits_level)]);
}

const segmentColors = {
  Base_pay: "#2457c5", Bonus: "#1d7a46", Health_coverage: "#0f766e",
  PTO_days: "#b45309", Role: "#6d28d9", Remote_policy: "#be123c"
};

function roundTo(value, places) {
  const factor = 10 ** places;
  return Math.round((Number(value) + Number.EPSILON) * factor) / factor;
}

function scoreReadout(result, caption) {
  const score = element("div", undefined, caption ? "mobile-score" : "score-readout");
  const exact = Number.isFinite(result.score_float) ? roundTo(result.score_float, 2).toFixed(2) : "";
  if (exact) score.title = "Exact score " + exact;
  if (caption) score.append(element("span", caption, "score-caption"));
  const value = element("div");
  value.append(String(result.score), element("small", " / 100"));
  const track = element("div", undefined, "score-track");
  const bar = element("span");
  bar.style.width = Math.max(0, Math.min(100, Number(result.score) || 0)) + "%";
  track.append(bar);
  score.append(value, track);
  return score;
}

function breakdownOf(result) {
  const points = result.category_breakdown || {};
  const normalized = result.normalized_values || {};
  return Object.keys(labels).map(key => ({
    key, label: labels[key], points: Number(points[key] || 0), normalized: Number(normalized[key] || 0)
  }));
}

function rankedChart(ordered) {
  const section = element("section", undefined, "rank-chart");
  section.setAttribute("aria-label", "Ranked scores");
  section.append(
    element("h3", "Ranked results"),
    element("p", "Offers ranked by overall score. Each bar is that offer's score, split by factor.", "chart-note")
  );
  const legend = element("ul", undefined, "rank-legend");
  for (const [key, label] of Object.entries(labels)) {
    const item = element("li");
    const swatch = element("i");
    swatch.style.background = segmentColors[key];
    item.append(swatch, document.createTextNode(label));
    legend.append(item);
  }
  const list = element("ol", undefined, "rank-list");
  for (const result of ordered) {
    const offer = result.offer;
    const title = displayName(offer);
    const parts = breakdownOf(result);
    const item = element("li", undefined, result.rank === 1 ? "rank-row recommended-row" : "rank-row");
    const meta = element("div");
    const descriptor = offer.libraryNumber ? "Saved offer " + offer.libraryNumber : roleName(offer.Role);
    meta.append(element("span", title, "rank-name"), element("span", descriptor, "rank-role"));
    if (result.rank === 1) meta.append(element("span", "Recommended", "recommended-badge"));
    const stack = element("div", undefined, "stack");
    const exact = Number.isFinite(result.score_float) ? roundTo(result.score_float, 2).toFixed(2) : String(result.score);
    const described = parts.filter(part => part.points > 0).map(part => part.label + " " + roundTo(part.points, 2)).join(", ");
    stack.setAttribute("role", "img");
    stack.setAttribute("aria-label", title + ", rank " + result.rank + ", score " + exact + " of 100. " + described);
    for (const part of parts) {
      if (part.points <= 0) continue;
      const segment = element("span", undefined, "segment");
      segment.dataset.factor = part.key;
      segment.style.width = part.points + "%";
      segment.style.background = segmentColors[part.key];
      segment.title = part.label + ": " + roundTo(part.points, 2) + " points";
      stack.append(segment);
    }
    const factors = element("details", undefined, "factor-scores");
    factors.append(element("summary", "Factor scores"));
    for (const part of parts) {
      const line = element("div", undefined, "factor-line");
      const meter = element("div", undefined, "meter");
      const fill = element("span");
      const portion = Math.max(0, Math.min(1, part.normalized));
      fill.style.width = (portion * 100) + "%";
      meter.append(fill);
      meter.title = part.label + " normalized " + roundTo(portion, 4);
      line.append(element("span", part.label), meter, element("span", roundTo(portion, 2).toFixed(2)));
      factors.append(line);
    }
    item.append(element("div", String(result.rank), "rank-index"), meta, stack, scoreReadout(result), factors);
    list.append(item);
  }
  section.append(legend, list);
  return section;
}

function renderComparison() {
  const root = $("comparisonContent");
  if (!results.length) {
    const prompt = librarySelection ? "Select saved offers in the library to rank them." : "Add offers to see your comparison.";
    root.replaceChildren(element("div", prompt, "empty"));
    return;
  }
  const ordered = [...results].sort((a, b) => {
    const difference = a.score_float - b.score_float;
    return (descending ? -difference : difference) || a.rank - b.rank;
  });
  const wrapper = element("div", undefined, "table-wrap");
  const table = element("table");
  const head = table.createTHead().insertRow();
  head.append(element("th", "Offer details"));
  const body = table.createTBody();
  const detailRows = rows.map(([label]) => {
    const row = body.insertRow();
    row.append(element("th", label));
    return row;
  });
  const totals = body.insertRow();
  totals.append(element("th", "Total weighted score"));
  const mobile = element("div", undefined, "mobile-cards");
  for (const result of ordered) {
    const offer = result.offer;
    const title = displayName(offer);
    const heading = element("th");
    heading.append(element("span", title, "company-name"));
    const descriptor = offer.libraryNumber ? "Saved offer " + offer.libraryNumber : roleName(offer.Role);
    heading.append(element("span", descriptor, "company-role"));
    const card = element("article", undefined, "mobile-offer");
    const details = element("div", undefined, "mobile-details");
    details.append(element("strong", title), element("span", descriptor));
    if (result.rank === 1) {
      heading.className = "recommended";
      card.classList.add("recommended");
      heading.append(element("span", "Recommended", "recommended-badge"));
      details.append(element("span", "Recommended"));
    }
    head.append(heading);
    for (const [label, value] of [["Base", money(offer.Base_pay)], ["Bonus", money(offer.Bonus)], ["Equity", money(offer.Equity_value ?? offer.equity)]]) {
      details.append(element("span", label + ": " + value));
    }
    rows.forEach(([, valueOf], index) => detailRows[index].append(element("td", valueOf(offer), "detail-note")));
    const extra = element("div");
    for (const [label, valueOf] of rows) extra.append(element("span", label + ": " + valueOf(offer), "detail-note"));
    const more = element("details");
    more.append(element("summary", "More details"), extra);
    details.append(more);
    const total = totals.insertCell();
    total.className = "score-cell";
    total.append(scoreReadout(result));
    card.append(element("div", String(result.rank), "mobile-rank"), details, scoreReadout(result, "Total score"));
    mobile.append(card);
  }
  wrapper.append(table);
  root.replaceChildren(rankedChart(ordered), wrapper, mobile);
}

function sampleResults() {
  const capped = (value, maximum) => roundTo(Math.min(1, Math.max(0, Number(value || 0) / maximum)), 4);
  return offers.map(offer => {
    const normalized_values = {
      Base_pay: capped(offer.Base_pay, 150000), Bonus: capped(offer.Bonus, 25000),
      Health_coverage: offer.Health_coverage === true ? 1 : 0, PTO_days: capped(offer.PTO_days, 25),
      Role: {full: 1, part: 0.5}[offer.Role] || 0, Remote_policy: {remote: 1, hybrid: 0.75, onsite: 0.4}[offer.Remote_policy] || 0
    };
    const category_breakdown = {};
    let total = 0;
    for (const key of Object.keys(defaults)) {
      const points = roundTo(normalized_values[key] * weights[key], 2);
      category_breakdown[key] = points;
      total += points;
    }
    return {offer, score_float: roundTo(total, 2), score: Math.round(total), category_breakdown, normalized_values};
  }).sort((a, b) => b.score_float - a.score_float).map((item, index) => ({...item, rank: index + 1}));
}

function preview() {
  comparisonMode = "preview";
  newestRequest++;
  $("compareButton").disabled = false;
  results = sampleResults();
  renderComparison();
  if (offers.length) status("Showing a local preview with sample scoring logic.");
  else status("Add at least one offer first.");
}

async function compareOffers() {
  if (!offers.length) {
    status(librarySelection ? "Select offers in the saved library first." : "Add at least one offer first.", "error");
    return;
  }
  comparisonMode = "api";
  const request = ++newestRequest;
  $("compareButton").disabled = true;
  status("Comparing offers with the scoring API…");
  // The API returns company names after sorting. Give each request entry a unique name
  // so two offers from the same company keep their own equity, notes and other details.
  const originals = new Map();
  const input = offers.map(offer => {
    const display = displayName(offer);
    let name = display;
    let suffix = 1;
    while (originals.has(name)) name = display + " (" + ++suffix + ")";
    originals.set(name, offer);
    const entry = {Company_name: name};
    for (const key of Object.keys(defaults)) entry[key] = offer[key] ?? null;
    return entry;
  });
  try {
    const response = await fetch(apiURL, {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({offers: input, weights})
    });
    const data = await response.json();
    if (request !== newestRequest) return;
    if (!response.ok) throw new Error(data.message || data.error || "Scoring request failed.");
    results = data.results.map(result => {
      const offer = originals.get(result.Company_name);
      if (!offer) throw new Error("The scoring API returned an unknown offer.");
      return {...result, offer};
    });
    renderComparison();
    status("Scores updated using your saved weights.", "success");
  } catch (error) {
    if (request !== newestRequest) return;
    results = [];
    renderComparison();
    const hint = onLocalServer ? "" : " Start the scoring API on port 8000 or use the sample preview.";
    status("Could not complete the scoring request. " + error.message + hint, "error");
  } finally {
    if (request === newestRequest) $("compareButton").disabled = false;
  }
}

function refreshComparison() {
  if (!offers.length) {
    newestRequest++;
    results = [];
    renderComparison();
    $("compareButton").disabled = false;
    status("");
  } else if (comparisonMode === "api") compareOffers();
  else preview();
}

function syncWeights() {
  for (const key of Object.keys(defaults)) {
    $("slider-" + key).value = weights[key];
    $("number-" + key).value = weights[key];
  }
  const total = Object.values(weights).reduce((sum, value) => sum + value, 0);
  $("weightTotal").textContent = total + "%";
  $("weightTotal").className = total === 100 ? "valid" : "invalid";
}

function changeWeight(key, value) {
  const others = Object.keys(defaults).filter(other => other !== key);
  const remaining = 100 - value;
  const oldTotal = others.reduce((sum, other) => sum + weights[other], 0);
  let used = 0;
  others.forEach((other, i) => {
    if (oldTotal === 0) weights[other] = Math.floor(remaining / others.length) + Number(i < remaining % others.length);
    else if (i === others.length - 1) weights[other] = remaining - used;
    else weights[other] = Math.floor(weights[other] * remaining / oldTotal);
    used += weights[other];
  });
  weights[key] = value;
  localStorage.setItem(weightStorage, JSON.stringify(weights));
  syncWeights();
  weightMessage("Weights saved.", "success");
  if (results.length || comparisonMode === "api") refreshComparison();
}

function buildWeightControls() {
  for (const [key, labelText] of Object.entries(labels)) {
    const row = element("div", undefined, "weight-row");
    const label = element("label", labelText);
    const slider = element("input");
    const number = element("input");
    slider.type = "range";
    slider.id = label.htmlFor = "slider-" + key;
    number.type = "number";
    number.id = "number-" + key;
    number.setAttribute("aria-label", labelText + " percentage");
    for (const control of [slider, number]) {
      control.min = 0;
      control.max = 100;
      control.step = 1;
    }
    slider.addEventListener("input", () => changeWeight(key, slider.valueAsNumber));
    number.addEventListener("change", () => {
      if (!Number.isInteger(number.valueAsNumber) || !number.validity.valid) {
        weightMessage("Enter a whole number from 0 to 100.", "error");
        number.value = weights[key];
      } else changeWeight(key, number.valueAsNumber);
    });
    const group = element("div", undefined, "weight-number");
    group.append(number, element("span", "%"));
    row.append(label, slider, group);
    $("weightControls").append(row);
  }
  syncWeights();
}

async function openLibrarySelection() {
  document.body.classList.add("library-selection");
  $("backToLibrary").hidden = false;
  $("comparisonTitle").textContent = "Offer comparison";
  document.querySelector("h1").textContent = "Rank selected offers";
  document.querySelector(".page-heading .subtitle").textContent = "Adjust your priority weights to compare your saved offers.";
  $("offerPanel").hidden = true;
  $("mockButton").parentElement.querySelector(".mock-label").hidden = true;
  $("mockButton").hidden = true;
  $("weightSettings").classList.add("open");
  $("weightsToggle").setAttribute("aria-expanded", "true");
  const positions = query.getAll("offer").map(Number);
  try {
    if (positions.length < 2 || positions.length > 10 || new Set(positions).size !== positions.length ||
        positions.some(value => !Number.isInteger(value) || value < 1 || value > 10)) {
      throw new Error("Select two or more saved offers in the library.");
    }
    const response = await fetch("/api/offers", {cache: "no-store", headers: offerRequestHeaders});
    const library = await response.json();
    if (!response.ok) throw new Error(library.error || "Unable to load saved offers.");
    offers = positions.map(position => {
      const offer = library[position - 1];
      if (!offer) throw new Error("This selection is no longer available. Select the offers again in the library.");
      return {...offer, libraryNumber: position};
    });
    await compareOffers();
  } catch (error) {
    renderComparison();
    status(error.message, "error");
  }
}

$("compareButton").addEventListener("click", compareOffers);
$("sortButton").addEventListener("click", () => {
  descending = !descending;
  $("sortButton").textContent = descending ? "↕ Sort ↓" : "↕ Sort ↑";
  if (results.length) renderComparison();
  else if (offers.length) refreshComparison();
});
$("weightsToggle").setAttribute("aria-controls", "weightSettings");
$("weightsToggle").setAttribute("aria-expanded", "false");
$("weightsToggle").addEventListener("click", () => {
  const open = $("weightSettings").classList.toggle("open");
  $("weightsToggle").setAttribute("aria-expanded", String(open));
});
$("closeWeights").addEventListener("click", () => {
  $("weightSettings").classList.remove("open");
  $("weightsToggle").setAttribute("aria-expanded", "false");
  $("weightsToggle").focus();
});
$("resetWeights").addEventListener("click", () => {
  weights = {...defaults};
  localStorage.removeItem(weightStorage);
  syncWeights();
  weightMessage("Default weights restored.", "success");
  if (results.length || comparisonMode === "api") refreshComparison();
});
buildWeightControls();

if (librarySelection) {
  openLibrarySelection();
} else {
  const saved = stored(offerStorage, []);
  if (Array.isArray(saved)) offers = saved;
  if (onLocalServer) $("backToLibrary").hidden = false;
  $("offerForm").addEventListener("submit", event => {
    event.preventDefault();
    if (!$("offerForm").reportValidity()) return;
    const offer = offerFromForm();
    if (!offer.Company_name) {
      status("Enter a company name.", "error");
      $("company").focus();
      return;
    }
    if (editingId) offers = offers.map(item => item.id === editingId ? offer : item);
    else if (offers.length >= 10) {
      status("You can compare up to 10 offers.", "error");
      return;
    } else offers.push(offer);
    persistOffers();
    resetForm();
    if (results.length || comparisonMode === "api") refreshComparison();
    else status(offer.Company_name + " saved. Preview scores or compare using the API.", "success");
  });
  $("clearFormButton").addEventListener("click", resetForm);
  $("mockButton").addEventListener("click", preview);
  for (const button of document.querySelectorAll(".mobile-nav [data-view]")) {
    button.addEventListener("click", () => {
      switchView(button.dataset.view);
      if (button.dataset.view === "results" && offers.length && !results.length) refreshComparison();
    });
  }
  $("aboutButton").addEventListener("click", () => $("aboutDialog").showModal());
  $("aboutClose").addEventListener("click", () => $("aboutDialog").close());
  renderOfferList();
  if (offers.length) preview();
}
