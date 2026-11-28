// Pure parsers for visible product text. No DOM, no network, no storage: they take strings or plain
// objects and return plain objects. Loaded two ways: injected into the page before extract.js (classic
// script, sets globalThis.FDIParse), and imported by the Node tests (same side effect).
(() => {
  const NUTRIENT_LABELS = [
    // [key, patterns matched against a nutrition-table row label]
    ["energy", /^(energy|calories|kcal)\b/i],
    ["protein", /^proteins?\b/i],
    ["total_sugars", /^(total\s+)?sugars?\b(?!.*added)/i],
    ["added_sugars", /^added\s+sugars?\b/i],
    ["carbohydrate", /^(total\s+)?carbohydrates?\b/i],
    ["saturated_fat", /^saturated\s+(fat|fatty\s+acids)\b/i],
    ["trans_fat", /^trans\s+(fat|fatty\s+acids)\b/i],
    ["total_fat", /^(total\s+)?fats?\b/i],
    ["fibre", /^(dietary\s+)?fib(re|er)\b/i],
    ["sodium", /^sodium\b/i],
  ];

  const clean = (s) => (typeof s === "string" ? s.replace(/\s+/g, " ").trim() : "");

  /** "₹ 1,249.50" / "Rs. 40" / "MRP ₹45" -> 1249.5, 40, 45; null if no rupee amount. */
  function parsePrice(text) {
    const t = clean(String(text ?? ""));
    const m = t.match(/(?:₹|rs\.?|inr)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)/i) || t.match(/^([0-9][0-9,]*(?:\.[0-9]{1,2})?)$/);
    if (!m) return null;
    const v = Number(m[1].replace(/,/g, ""));
    return Number.isFinite(v) && v > 0 && v <= 100000 ? v : null;
  }

  /** First pack-size phrase such as "200 g", "1.5 l", "4 x 70 g", "500ml"; null if none. */
  function parsePackSize(text) {
    const t = clean(String(text ?? ""));
    const multi = t.match(/\b(\d+)\s*[x×]\s*(\d+(?:\.\d+)?)\s*(kg|g|gm|gms|grams?|ml|l|ltr|litres?|liters?)\b/i);
    if (multi) return `${multi[1]} x ${multi[2]} ${unit(multi[3])}`;
    const one = t.match(/\b(\d+(?:\.\d+)?)\s*(kg|g|gm|gms|grams?|ml|l|ltr|litres?|liters?)\b/i);
    return one ? `${one[1]} ${unit(one[2])}` : null;
  }

  function unit(u) {
    const l = u.toLowerCase();
    if (l === "kg") return "kg";
    if (l.startsWith("g")) return "g";
    if (l === "ml") return "ml";
    return "l";
  }

  /** The first schema.org Product in a list of parsed JSON-LD documents (handles @graph and arrays). */
  function findProduct(docs) {
    const queue = [...docs];
    while (queue.length) {
      const d = queue.shift();
      if (!d || typeof d !== "object") continue;
      if (Array.isArray(d)) { queue.push(...d); continue; }
      const type = [].concat(d["@type"] || []).map(String);
      if (type.some((t) => /(^|\/)Product$/i.test(t))) return d;
      if (d["@graph"]) queue.push(d["@graph"]);
    }
    return null;
  }

  /** Only the fields the analysis needs, from a schema.org Product. Nothing else is kept. */
  function fieldsFromJsonLd(product) {
    if (!product) return {};
    const out = {};
    const name = clean(product.name);
    if (name) out.name = name.slice(0, 200);
    const brand = typeof product.brand === "string" ? product.brand : product.brand?.name;
    if (clean(brand)) out.brand = clean(brand).slice(0, 200);
    const offer = [].concat(product.offers || [])[0];
    const price = offer && (offer.price ?? offer.lowPrice);
    const currency = offer && (offer.priceCurrency || "INR");
    if (price != null && /^inr$/i.test(currency)) {
      const v = parsePrice(String(price));
      if (v) out.price_inr = v;
    }
    const size = parsePackSize([product.size, product.weight?.value && `${product.weight.value} ${product.weight.unitText || product.weight.unitCode || ""}`, name].filter(Boolean).join(" "));
    if (size) out.pack_size_text = size;
    const gtin = String(product.gtin13 || product.gtin || product.gtin12 || product.gtin8 || "").replace(/\D/g, "");
    if (gtin.length >= 8 && gtin.length <= 14) out.barcode = gtin;
    const image = [].concat(product.image || [])[0];
    const img = typeof image === "string" ? image : image?.url;
    if (img && /^https:\/\//.test(img)) out.image_url = img.slice(0, 2048);
    return out;
  }

  /** Rows of [label, value] from a visible nutrition table -> {nutrition, nutrition_basis}. */
  function parseNutritionRows(rows, headerText = "") {
    const nutrition = {};
    for (const [rawLabel, rawValue] of rows) {
      const label = clean(rawLabel);
      const value = clean(rawValue);
      if (!label || !/\d/.test(value)) continue;
      for (const [key, re] of NUTRIENT_LABELS) {
        if (re.test(label) && !(key in nutrition)) {
          nutrition[key] = value.slice(0, 40);
          break;
        }
      }
    }
    if (!Object.keys(nutrition).length) return {};
    const basis = /100\s*ml/i.test(headerText) ? "per_100ml" : /100\s*g/i.test(headerText) ? "per_100g" : null;
    return basis ? { nutrition, nutrition_basis: basis } : { nutrition };
  }

  const api = { parsePrice, parsePackSize, findProduct, fieldsFromJsonLd, parseNutritionRows };
  globalThis.FDIParse = api;
})();
