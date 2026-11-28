// Injected into the current tab ONLY when the user clicks the extension AND the backend's site policy
// says "auto_fill" for this site. Runs once and returns a plain object; it installs no listeners and
// keeps nothing.
//
// What it reads: schema.org Product JSON-LD, og:title / og:image meta tags, the main heading, and a
// visible nutrition table. What it never touches: document.cookie, localStorage, sessionStorage,
// IndexedDB, form fields, network requests, or anything about the user's account.
(() => {
  const P = globalThis.FDIParse;
  const fields = {};
  const origin = {};
  const put = (key, value) => {
    if (value == null || value === "" || key in fields) return;
    fields[key] = value;
    origin[key] = "page";
  };

  // 1. Structured data the page publishes for search engines.
  const docs = [];
  for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
    try { docs.push(JSON.parse(s.textContent || "")); } catch { /* malformed JSON-LD: skip */ }
  }
  for (const [k, v] of Object.entries(P.fieldsFromJsonLd(P.findProduct(docs)))) put(k, v);

  // 2. Visible title as a fallback for the name and pack size.
  const meta = (p) => document.querySelector(`meta[property="${p}"]`)?.getAttribute("content") || "";
  const h1 = document.querySelector("h1")?.innerText || "";
  const title = (h1 || meta("og:title")).replace(/\s+/g, " ").trim();
  put("name", title.slice(0, 200) || null);
  put("pack_size_text", P.parsePackSize(title));
  const ogImage = meta("og:image");
  put("image_url", /^https:\/\//.test(ogImage) ? ogImage.slice(0, 2048) : null);

  // 3. A nutrition table, only if one is rendered and visible.
  const visible = (el) => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  for (const table of document.querySelectorAll("table")) {
    if (!visible(table)) continue;
    const text = table.innerText || "";
    if (!/energy|protein|carbohydrate|nutrition/i.test(text)) continue;
    const rows = [...table.querySelectorAll("tr")].map((tr) => {
      const cells = [...tr.querySelectorAll("th,td")].map((c) => c.innerText);
      return [cells[0] || "", cells[1] || ""];
    });
    const header = (table.querySelector("thead")?.innerText || table.caption?.innerText || rows[0]?.join(" ") || "");
    const n = P.parseNutritionRows(rows, header);
    if (n.nutrition) {
      put("nutrition", n.nutrition);
      put("nutrition_basis", n.nutrition_basis || null);
      break;
    }
  }

  return { fields, origin, page_url: location.href };
})();
