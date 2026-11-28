import type { AnalysisStatus, EvidenceLabel, IngredientItem, Preference } from "./types";

/** Meanings from the methodology (src/core/schema.py); the API's own text wins when present. */
export const EVIDENCE_LABELS: Record<EvidenceLabel, { title: string; meaning: string }> = {
  declared: { title: "Declared", meaning: "Stated by the product listing or package." },
  derived: { title: "Derived", meaning: "Calculated from declared data (for example, price per 100 g or a per-serving value scaled to 100 g)." },
  interpreted: { title: "Interpreted", meaning: "Judged against a defined benchmark or rule (for example, a category guessed from the name)." },
  verified: { title: "Verified", meaning: "Checked against an authoritative source." },
  unknown: { title: "Unknown", meaning: "Cannot be established from the available evidence. Missing is never treated as zero." },
};

export const EVIDENCE_ORDER: EvidenceLabel[] = ["declared", "derived", "interpreted", "verified", "unknown"];

export type Tone = "green" | "teal" | "amber" | "slate" | "blue" | "violet" | "rose";

export const EVIDENCE_TONE: Record<EvidenceLabel, Tone> = {
  declared: "blue",
  derived: "teal",
  interpreted: "violet",
  verified: "green",
  unknown: "slate",
};

export function evidenceMeaning(label: string): string {
  return EVIDENCE_LABELS[label as EvidenceLabel]?.meaning ?? "Evidence label reported by the analysis.";
}

export const CLAIM_STATUSES: Record<string, { short: string; meaning: string; tone: Tone }> = {
  "consistent with available evidence": {
    short: "Consistent with available evidence",
    meaning: "The declared values meet the regulatory condition for this claim.",
    tone: "teal",
  },
  "requires context": {
    short: "Requires context",
    meaning: "The claim may be technically met but needs context to be understood fairly.",
    tone: "blue",
  },
  "potential inconsistency for review": {
    short: "Potential inconsistency for review",
    meaning:
      "The declared values do not appear to meet the condition we checked. This is a prompt for review, not a finding of wrongdoing; some routes (such as per-serving) may not have been checked.",
    tone: "amber",
  },
  "cannot be verified from available information": {
    short: "Cannot be verified",
    meaning: "Information needed to check the claim is missing from the listing.",
    tone: "slate",
  },
};

export function claimStatusInfo(status: string) {
  return (
    CLAIM_STATUSES[status] ?? { short: status, meaning: "Status reported by the claim check.", tone: "slate" as Tone }
  );
}

export const ANALYSIS_STATUS: Record<AnalysisStatus, { title: string; meaning: string; tone: Tone }> = {
  complete: { title: "Complete", meaning: "All core fields were found.", tone: "teal" },
  partial: {
    title: "Partial data",
    meaning: "Some fields were not found. Scores use only what is known and weights are renormalised.",
    tone: "amber",
  },
  insufficient_data: {
    title: "Insufficient data",
    meaning: "Too little information was found to score this product reliably.",
    tone: "slate",
  },
};

export const INGREDIENT_STATUS: Record<string, { title: string; meaning: string; uncertain: boolean }> = {
  matched: { title: "Matched", meaning: "Matched a term in the ingredient dictionary.", uncertain: false },
  fuzzy_match: {
    title: "Fuzzy match",
    meaning: "Matched approximately (spelling or wording differs). Check the original text.",
    uncertain: true,
  },
  uncertain: { title: "Uncertain", meaning: "Could not be matched confidently to a known ingredient.", uncertain: true },
  none: { title: "No match", meaning: "Not found in the ingredient dictionary.", uncertain: true },
};

/** Status from the API when present, else derived from `match` for older backend output. */
export function ingredientStatus(item: IngredientItem): string {
  if (item.status) return item.status;
  switch (item.match) {
    case "exact":
    case "contained":
      return "matched";
    case "fuzzy":
      return "fuzzy_match";
    case "none":
      return "none";
    default:
      return "uncertain";
  }
}

export const PREFERENCES: { id: Preference; label: string; hint: string }[] = [
  { id: "balanced", label: "Balanced", hint: "Uses the methodology's dimension weights." },
  { id: "nutrition", label: "Nutrition", hint: "Ranks by the nutrition score." },
  { id: "price", label: "Lower unit price", hint: "Ranks by price per 100 g/ml." },
  { id: "transparency", label: "Transparency", hint: "Ranks by how fully the label is disclosed." },
];

export const DIMENSIONS = ["nutrition", "ingredients", "transparency", "claims", "value"] as const;

export const DIMENSION_INFO: Record<string, string> = {
  nutrition: "Nutrient sub-scores against sourced benchmarks, per 100 g/ml.",
  ingredients: "Ingredient-list signals of processing and disclosure (not safety findings).",
  transparency: "How completely the listing discloses core fields.",
  claims: "Whether printed claims match the regulatory conditions we can check.",
  value: "Price per 100 g/ml against stored products in the same category.",
};

export const ANALYSIS_STEPS = [
  "Validating URL",
  "Fetching page",
  "Reading structured data",
  "Parsing page",
  "Normalising",
  "Scoring",
];

export const LIGHT_LABEL: Record<string, string> = { green: "Green", yellow: "Amber", red: "Red" };

/* ------------------------------------------------------------------ source trust labels */

export type TrustLevel = "label_verified" | "source_verified" | "retailer_listing" | "community_db" | "search_estimate" | "user_submitted" | "unverified" | "synthetic";

export const TRUST_INFO: Record<TrustLevel, { title: string; meaning: string; tone: Tone }> = {
  label_verified: { title: "Label verified", meaning: "Values were checked against the printed pack label.", tone: "green" },
  source_verified: { title: "Source verified", meaning: "The source record has a recorded verification date.", tone: "green" },
  retailer_listing: { title: "Retailer listing", meaning: "Read from the retailer's own product page. Listings can be incomplete or out of date, and were not checked against the pack.", tone: "blue" },
  community_db: { title: "Open Food Facts", meaning: "A crowd-sourced Open Food Facts record (ODbL). Not checked against the pack.", tone: "teal" },
  search_estimate: { title: "Search-grounded estimate", meaning: "Found by a web search. Useful as a pointer, not checked against the pack.", tone: "amber" },
  user_submitted: { title: "User submitted", meaning: "Supplied as a photo, saved page, invoice or typed entry. Not independently verified.", tone: "amber" },
  unverified: { title: "Unverified", meaning: "No verification is recorded for this source.", tone: "slate" },
  synthetic: { title: "Synthetic demo", meaning: "Created for demonstration. It does not describe a real product on sale.", tone: "violet" },
};

/**
 * Trust level of a product's source, from fields the API already returns. Only states what is recorded:
 * "Label verified" needs an explicit label check, which the API does not report yet, so it is never inferred.
 */
export function sourceTrust(
  source: { source_type?: string | null; extraction_method?: string | null; last_verified_at?: string | null } | null | undefined,
  isSynthetic = false,
): TrustLevel {
  if (isSynthetic) return "synthetic";
  if (!source) return "unverified";
  if (source.extraction_method === "web-search") return "search_estimate";
  if (["saved_page", "photo", "manual"].includes(source.source_type ?? "")) return "user_submitted";
  if (source.last_verified_at) return "source_verified";
  if (source.source_type === "url") return "retailer_listing";
  if (source.source_type === "open_food_facts") return "community_db";
  return "unverified";
}

/** Product identity classes from src/normalise/match_class.py, in consumer wording. */
export const MATCH_INFO: Record<string, { title: string; meaning: string; tone: Tone }> = {
  exact: { title: "Exact SKU match", meaning: "Same product and pack, settled by a matching barcode.", tone: "green" },
  same_listing: { title: "Same product", meaning: "Recorded against this product with the same pack size. No barcode check on this price.", tone: "teal" },
  probable: { title: "Probable match", meaning: "Very likely the same product (brand, name and pack agree) but no barcode confirms it.", tone: "blue" },
  different_variant: { title: "Different variant", meaning: "Same brand and product, but a different pack size or variant. Compare the unit price, not the pack price.", tone: "amber" },
  alternative: { title: "Alternative product", meaning: "A different product in the same category. A comparison candidate, not the same item.", tone: "violet" },
  unknown_pack: { title: "Pack size not stated", meaning: "This price has no pack size, so it cannot be compared per 100 g/ml.", tone: "slate" },
  unresolved: { title: "Unresolved", meaning: "Not enough agreement to say it is the same product.", tone: "slate" },
};
