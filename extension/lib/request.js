// Turn the reviewed form into the request body. Pure: no DOM, no chrome APIs, so it is unit-tested.
// Only the fields listed here can ever leave the browser; the backend also rejects any other key.

const TEXT_FIELDS = ["name", "brand", "variant", "category", "pack_size_text", "ingredients_text", "image_url"];
const NUTRIENTS = ["energy", "protein", "carbohydrate", "total_sugars", "added_sugars", "total_fat",
                   "saturated_fat", "trans_fat", "fibre", "sodium"];

function rupees(text, label) {
  const t = String(text ?? "").replace(/[₹,\s]|rs\.?/gi, "");
  if (!t) return null;
  const v = Number(t);
  if (!Number.isFinite(v) || v <= 0 || v > 100000) throw new Error(`${label} should be an amount in rupees, like 40.`);
  return v;
}

export function buildRequest(values, { pageUrl, captureMode, origin = {}, policyVersion, extensionVersion,
                                       confirmed, now = new Date() }) {
  if (!confirmed) throw new Error("Tick the box to confirm you checked the values.");
  const name = String(values.name ?? "").trim();
  if (!name) throw new Error("Enter the product name.");

  const fields = {};
  for (const key of TEXT_FIELDS) {
    const v = String(values[key] ?? "").trim();
    if (v) fields[key] = v;
  }
  const price = rupees(values.price_inr, "Price");
  const mrp = rupees(values.mrp_inr, "MRP");
  if (price != null) fields.price_inr = price;
  if (mrp != null) fields.mrp_inr = mrp;
  if (price != null && !fields.pack_size_text) throw new Error("Enter the pack size the price is for, like 200 g.");

  const barcode = String(values.barcode ?? "").replace(/\s/g, "");
  if (barcode) {
    if (!/^\d{8,14}$/.test(barcode)) throw new Error("The barcode should be 8 to 14 digits.");
    fields.barcode = barcode;
  }

  const nutrition = {};
  for (const key of NUTRIENTS) {
    const v = String(values.nutrition?.[key] ?? "").trim();
    if (v) nutrition[key] = v.slice(0, 40);
  }
  if (Object.keys(nutrition).length) {
    if (!values.nutrition_basis) throw new Error("Choose per 100 g or per 100 ml for the nutrition values.");
    fields.nutrition = nutrition;
    fields.nutrition_basis = values.nutrition_basis;
  }

  const fieldOrigin = {};
  for (const key of Object.keys(fields)) {
    const k = key === "nutrition_basis" ? "nutrition" : key;
    fieldOrigin[key] = origin[k] === "page" ? "page" : "user";
  }

  const body = {
    page_url: pageUrl,
    observed_at: now.toISOString(),
    extension_version: extensionVersion,
    capture_mode: captureMode === "auto_fill" ? "auto_fill" : "user_entry",
    fields,
    field_origin: fieldOrigin,
    user_confirmed: true,
  };
  if (policyVersion) body.policy_version = policyVersion;
  const place = String(values.place ?? "").trim();
  if (place) body.place = place.slice(0, 60);
  return body;
}
