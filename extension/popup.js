// Popup: decide the mode from the backend's site policy, optionally read the page (auto_fill sites only),
// let the user review every field, and send only after they confirm.

import { sendObservation, settings, sitePolicy } from "./lib/api.js";
import { hostOf, policyFor } from "./lib/policy.js";
import { buildRequest } from "./lib/request.js";

const $ = (id) => document.getElementById(id);
const form = $("review");
const status = (text) => { $("status").textContent = text; };
const VERSION = chrome.runtime.getManifest().version;

let tab = null;
let site = null;
let policy = null;
let captureMode = "user_entry";
const origin = {};   // field -> "page" | "user"

function setField(name, value) {
  const el = name.startsWith("nutrient:")
    ? form.querySelector(`[data-nutrient="${name.slice(9)}"]`)
    : form.elements.namedItem(name);
  if (!el || value == null || value === "") return;
  el.value = String(value);
  el.classList.add("from-page");
  el.title = "Read from the page. Check it before sending.";
}

function fillFromPage(result) {
  for (const [key, value] of Object.entries(result.fields || {})) {
    if (key === "nutrition") {
      for (const [n, v] of Object.entries(value)) setField("nutrient:" + n, v);
      $("nutrition-box").open = true;
    } else {
      setField(key, value);
    }
  }
  Object.assign(origin, result.origin || {});
}

// Any edit by the user makes that field theirs.
form.addEventListener("input", (e) => {
  const el = e.target;
  if (el.id === "confirm") return;
  el.classList.remove("from-page");
  const key = el.dataset.nutrient ? "nutrition" : el.name;
  if (key) origin[key] = "user";
});

$("confirm").addEventListener("change", (e) => { $("send").disabled = !e.target.checked; });

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  $("form-error").hidden = true;
  let body;
  try {
    body = buildRequest(readForm(), { pageUrl: tab.url, captureMode, origin, policyVersion: policy.policy_version,
                                      extensionVersion: VERSION, confirmed: $("confirm").checked });
  } catch (err) {
    showError(err.message);
    return;
  }
  $("send").disabled = true;
  status("Analysing…");
  try {
    const result = await sendObservation(body);
    form.hidden = true;
    renderPanel(result);
    status("Done.");
  } catch (err) {
    showError(err.message);
    status("Not sent.");
    $("send").disabled = false;
  }
});

function readForm() {
  const values = {};
  for (const el of form.querySelectorAll("input[name], select[name], textarea[name]")) values[el.name] = el.value;
  values.nutrition = {};
  for (const el of form.querySelectorAll("[data-nutrient]")) values.nutrition[el.dataset.nutrient] = el.value;
  return values;
}

function showError(msg) {
  $("form-error").textContent = msg;
  $("form-error").hidden = false;
}

// Everything from the server is written with textContent, never as HTML.
function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function renderPanel(r) {
  const panel = $("panel");
  panel.replaceChildren();
  const head = el("div", null, "card");
  head.append(el("h2", [r.product.brand, r.product.name].filter(Boolean).join(" ")));
  head.append(el("div", r.score.grade ? `Grade ${r.score.grade}` : "No grade yet", "grade"));
  head.append(el("div", r.score.overall != null ? `Overall ${r.score.overall} / 100 (${r.score.status})`
                                                  : `Status: ${r.score.status}`));
  if (r.score.missing_fields?.length) head.append(el("div", "Missing: " + r.score.missing_fields.join(", "), "note"));
  panel.append(head);

  const facts = el("dl");
  const add = (k, v) => { if (v != null && v !== "") { facts.append(el("dt", k), el("dd", String(v))); } };
  if (r.match) add("Match", `${r.match.classification} (${r.match.confidence})${r.attached_to_match ? ", price added to it" : ""}`);
  if (r.unit_price?.price_per_100 != null) add("Unit price", `₹${r.unit_price.price_per_100} per ${r.unit_price.basis || "100 g"}`);
  if (r.unit_price?.category_median != null) add("Category median", `₹${r.unit_price.category_median}`);
  if (r.prices?.cheapest) add("Cheapest seen", r.prices.cheapest);
  if (r.prices) add("Price records", r.prices.observations);
  const pc = el("div", null, "card");
  pc.append(facts);
  panel.append(pc);

  if (r.alternatives?.length) {
    const alt = el("div", null, "card");
    alt.append(el("strong", "Better alternatives"));
    const ul = el("ul");
    for (const a of r.alternatives) {
      ul.append(el("li", `${[a.brand, a.name].filter(Boolean).join(" ")}: grade ${a.grade ?? "?"}` +
                         (a.price_per_100 != null ? `, ₹${a.price_per_100}/100` : "")));
    }
    alt.append(ul);
    panel.append(alt);
  }

  const prov = el("p", `Source: ${r.provenance.source}, seen ${new Date(r.provenance.observed_at).toLocaleString()}.`, "note");
  panel.append(prov);
  if (r.web_url) {
    const a = el("a", "Open the full report");
    a.href = r.web_url;
    a.target = "_blank";
    a.rel = "noopener";
    panel.append(a);
  }
  panel.append(el("p", r.disclaimer, "note"));
  panel.hidden = false;
}

async function start() {
  [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const host = hostOf(tab?.url || "");
  if (!host) {
    status("Open a product page in this tab first.");
    return;
  }
  policy = await sitePolicy();
  site = policyFor(policy, host);
  const { place } = await settings();

  if (site.mode === "blocked") {
    status(`${host} does not allow this extension.`);
    $("mode-note").textContent = site.reason;
    $("mode-note").hidden = false;
    return;
  }

  if (site.mode === "auto_fill") {
    try {
      const [res] = await chrome.scripting.executeScript({
        target: { tabId: tab.id }, files: ["lib/parse.js", "extract.js"] });
      if (res?.result) {
        fillFromPage(res.result);
        captureMode = "auto_fill";
      }
      status(`Read the visible product details on ${host}.`);
    } catch {
      status(`Could not read ${host}. Type the values you see.`);
    }
  } else {
    status(`Type the details you see on ${host}.`);
    $("mode-note").textContent = site.reason + " The extension does not read this page.";
    $("mode-note").hidden = false;
  }
  if (place) form.elements.namedItem("place").value = place;
  form.hidden = false;
}

start();
