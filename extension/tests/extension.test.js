// node --test tests/   (no dependencies). Sample values are made up for the test.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import "../lib/parse.js";
import { hostOf, policyFor, OFFLINE_POLICY } from "../lib/policy.js";
import { buildRequest } from "../lib/request.js";

const P = globalThis.FDIParse;
const ROOT = fileURLToPath(new URL("..", import.meta.url));

test("prices and pack sizes are read from visible text", () => {
  assert.equal(P.parsePrice("₹ 1,249.50"), 1249.5);
  assert.equal(P.parsePrice("MRP Rs. 45"), 45);
  assert.equal(P.parsePrice("40"), 40);
  assert.equal(P.parsePrice("Out of stock"), null);
  assert.equal(P.parsePackSize("Sample Oat Biscuits 200g"), "200 g");
  assert.equal(P.parsePackSize("Juice 1.5 Ltr"), "1.5 l");
  assert.equal(P.parsePackSize("Noodles 4 x 70 g pack"), "4 x 70 g");
  assert.equal(P.parsePackSize("Family pack"), null);
});

test("JSON-LD product keeps only the needed fields", () => {
  const docs = [{ "@context": "https://schema.org", "@graph": [
    { "@type": "BreadcrumbList" },
    { "@type": "Product", name: "Sample Oat Biscuits 200 g", brand: { "@type": "Brand", name: "Sample Mills" },
      gtin13: "8900000000017", image: ["https://img.example/p.jpg"], sku: "X1", aggregateRating: { ratingValue: 4 },
      offers: { "@type": "Offer", price: "50.00", priceCurrency: "INR", seller: { name: "Someone" } } },
  ] }];
  const fields = P.fieldsFromJsonLd(P.findProduct(docs));
  assert.deepEqual(fields, { name: "Sample Oat Biscuits 200 g", brand: "Sample Mills", price_inr: 50,
                             pack_size_text: "200 g", barcode: "8900000000017",
                             image_url: "https://img.example/p.jpg" });
});

test("a price in another currency is not taken as rupees", () => {
  const fields = P.fieldsFromJsonLd({ "@type": "Product", name: "X", offers: { price: "3", priceCurrency: "USD" } });
  assert.equal(fields.price_inr, undefined);
});

test("nutrition table rows map to the backend's nutrient keys", () => {
  const n = P.parseNutritionRows([
    ["Nutrient", "Per 100 g"], ["Energy", "480 kcal"], ["Protein", "7 g"], ["Total Fat", "20 g"],
    ["Saturated Fat", "9 g"], ["Trans Fat", "0 g"], ["Total Sugars", "22 g"], ["Added Sugars", "18 g"],
    ["Sodium", "400 mg"], ["Vitamin C", "1 mg"],
  ], "Nutrient Per 100 g");
  assert.equal(n.nutrition_basis, "per_100g");
  assert.deepEqual(n.nutrition, { energy: "480 kcal", protein: "7 g", total_fat: "20 g", saturated_fat: "9 g",
                                  trans_fat: "0 g", total_sugars: "22 g", added_sugars: "18 g", sodium: "400 mg" });
});

test("site policy: subdomains follow parents, unknown and offline default to typing", () => {
  const pol = { default_mode: "user_entry", sites: [{ host: "openfoodfacts.org", mode: "auto_fill" },
                                                    { host: "blinkit.com", mode: "user_entry" }] };
  assert.equal(hostOf("https://www.blinkit.com/prn/x"), "blinkit.com");
  assert.equal(hostOf("chrome://extensions"), null);
  assert.equal(policyFor(pol, "in.openfoodfacts.org").mode, "auto_fill");
  assert.equal(policyFor(pol, "blinkit.com").mode, "user_entry");
  assert.equal(policyFor(pol, "notblinkit.com").mode, "user_entry");
  assert.equal(policyFor(OFFLINE_POLICY, "openfoodfacts.org").mode, "user_entry");
});

test("request body carries only reviewed product fields", () => {
  const body = buildRequest(
    { name: " Oat Biscuits ", brand: "Sample Mills", pack_size_text: "200 g", price_inr: "₹50", mrp_inr: "",
      barcode: "", place: "560001", category: "", nutrition_basis: "per_100g", nutrition: { energy: "480" } },
    { pageUrl: "https://blinkit.com/prn/x", captureMode: "user_entry", origin: { name: "page" },
      policyVersion: "2026-11-21", extensionVersion: "0.1.0", confirmed: true, now: new Date("2026-11-21T10:00:00Z") });
  assert.deepEqual(Object.keys(body).sort(), ["capture_mode", "extension_version", "field_origin", "fields",
    "observed_at", "page_url", "place", "policy_version", "user_confirmed"]);
  assert.deepEqual(body.fields, { name: "Oat Biscuits", brand: "Sample Mills", pack_size_text: "200 g",
                                  price_inr: 50, nutrition: { energy: "480" }, nutrition_basis: "per_100g" });
  assert.equal(body.field_origin.name, "page");
  assert.equal(body.field_origin.price_inr, "user");
  assert.equal(body.observed_at, "2026-11-21T10:00:00.000Z");
});

test("request refuses to build without confirmation or with a price but no pack size", () => {
  const opts = { pageUrl: "https://x.example/p", captureMode: "user_entry", confirmed: false };
  assert.throws(() => buildRequest({ name: "X" }, opts), /confirm/);
  assert.throws(() => buildRequest({ name: "X", price_inr: "10" }, { ...opts, confirmed: true }), /pack size/);
  assert.throws(() => buildRequest({ name: "X", barcode: "12" }, { ...opts, confirmed: true }), /barcode/);
});

test("manifest asks for the minimum permissions", () => {
  const m = JSON.parse(readFileSync(join(ROOT, "manifest.json"), "utf8"));
  assert.equal(m.manifest_version, 3);
  assert.deepEqual(m.permissions.sort(), ["activeTab", "scripting", "storage"]);
  assert.equal(m.content_scripts, undefined);   // nothing runs on page load
  assert.equal(m.background, undefined);
  for (const p of m.host_permissions) assert.match(p, /^http:\/\/(localhost|127\.0\.0\.1):8000\/\*$/);
});

test("no source file reads cookies, web storage or credentials", () => {
  const files = [];
  const walk = (d) => readdirSync(d).forEach((f) => {
    const p = join(d, f);
    if (f === "tests" || f === "node_modules") return;
    statSync(p).isDirectory() ? walk(p) : p.endsWith(".js") && files.push(p);
  });
  walk(ROOT);
  const banned = /document\.cookie|localStorage|sessionStorage|indexedDB|chrome\.cookies|credentials:\s*"include"|type="password"|\.password\b/;
  for (const f of files) {
    const code = readFileSync(f, "utf8").replace(/\/\/.*$/gm, "");  // comments may name what is NOT done
    assert.doesNotMatch(code, banned, f);
  }
});
