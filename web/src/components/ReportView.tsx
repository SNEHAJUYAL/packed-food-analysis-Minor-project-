"use client";

import Link from "next/link";
import { NutrientExtras } from "./NutrientExtras";
import { PricePanel } from "./PricePanel";
import Image from "next/image";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { AlternativesPanel } from "./AlternativesPanel";
import { AiExplanationPanel, LocalAlternativesPanel } from "./AiInsightsPanel";
import { AnalysisStatusBadge, EvidenceBadge, FreshnessTag, GradeBadge, MatchBadge, SyntheticBadge, TrustLabel } from "./badges";
import { ClaimPanel } from "./ClaimPanel";
import { DataQuality } from "./DataQuality";
import { IngredientExplorer } from "./IngredientExplorer";
import { NutritionTable } from "./NutritionTable";
import { ScoreSummary } from "./ScoreSummary";
import { IconAlert, IconChevronRight, IconImage } from "./icons";
import { Breadcrumbs, Card, ExternalLink, buttonClass } from "./ui";
import { basisLabel, formatInr, formatNumber, formatTimestamp, hostOf, humanize, safeHref, unitFromBasis } from "@/lib/format";
import { MATCH_INFO, sourceTrust } from "@/lib/labels";
import { recentStore } from "@/lib/recent";
import type { Evidence, ProductAnalysis } from "@/lib/types";

const SECTIONS = [
  { id: "score", label: "Score" },
  { id: "explained", label: "Explained" },
  { id: "nutrition", label: "Nutrition" },
  { id: "micronutrients", label: "Minerals" },
  { id: "prices", label: "Prices" },
  { id: "ingredients", label: "Ingredients" },
  { id: "claims", label: "Claims" },
  { id: "quality", label: "Evidence" },
  { id: "alternatives", label: "Alternatives" },
];

function Field({ label, ev, children }: { label: string; ev?: Evidence | null; children?: ReactNode }) {
  // A field the API did not send at all (ev null/undefined) is "Not found" too, never the text "undefined".
  const known = ev ? ev.value !== null && ev.value !== undefined && ev.value !== "" : children !== undefined && children !== null;
  return (
    <div className="min-w-0 rounded-xl bg-slate-50/70 px-3 py-2.5">
      <dt className="text-[11px] font-medium uppercase tracking-wider text-muted">{label}</dt>
      <dd className="mt-0.5 flex flex-wrap items-center gap-1.5 text-sm text-ink">
        {known ? children ?? String(ev?.value) : <span className="text-muted">Not found</span>}
        {ev ? <EvidenceBadge label={ev.label} source={ev.source} note={ev.note} /> : null}
      </dd>
    </div>
  );
}

export function StatusBanner({ analysis }: { analysis: ProductAnalysis }) {
  if (analysis.status === "complete") return null;
  const partial = analysis.status === "partial";
  const missing = analysis.missing_fields ?? [];
  return (
    <div role="status" className={`rounded-[var(--radius-card)] border p-4 text-sm sm:p-5 ${partial ? "border-[#f1d2a8] bg-[#fdf6ec] text-[#5c3a10]" : "border-slate-300 bg-slate-100 text-slate-800"}`}>
      <p className="font-semibold">{partial ? "Partial data" : "Insufficient data"}</p>
      <p className="mt-1">
        {partial
          ? "Some information was not found on the listing. Scores use only what is known, unscored parts are left out rather than counted as zero, and the remaining weights are renormalised."
          : "Too little information was found to score this product reliably. What was found is shown below with its evidence label."}
      </p>
      {missing.length ? <p className="mt-1">Missing: {missing.map(humanize).join(", ")}.</p> : null}
    </div>
  );
}

export function ReportView({ analysis, showAlternatives = true }: { analysis: ProductAnalysis; showAlternatives?: boolean }) {
  const { report, source } = analysis;
  const p = report.product;
  const href = safeHref(source?.source_url ?? p.source_url);
  const unit = unitFromBasis(p.nutrition_basis);
  const pricePer100 = report.dimensions.value?.price_per_100 ?? null;
  const name = p.name?.value || "Unnamed product";
  const imageUrl = p.image_url?.value;
  const [imageFailed, setImageFailed] = useState(false);
  const localImage = analysis.extras?.image_local;
  const safeImageUrl = typeof localImage === "string" && /^\/product-images\/[\w.-]+$/.test(localImage)
    ? localImage
    : typeof imageUrl === "string" && /^https:\/\//i.test(imageUrl) ? imageUrl : null;

  const overall = report.overall;
  const trust = sourceTrust(source, analysis.is_synthetic);
  const packText = p.pack_size?.value != null ? `${formatNumber(p.pack_size.value)} ${p.pack_unit?.value ?? ""}`.trim() : null;
  const variant = p.variant?.value ? String(p.variant.value) : null;
  const price = p.price_inr?.value ?? null;
  const mrp = p.mrp_inr?.value ?? null;
  const allergens = report.ingredients_normalised?.allergens ?? p.allergens ?? [];
  const hasIngredients = Boolean(p.ingredients_raw?.value) || Boolean(report.ingredients_normalised?.items?.length);
  const claims = report.dimensions.claims?.claims ?? [];
  const flagged = claims.filter((c) => c.status === "potential inconsistency for review").length;
  const offMatch = analysis.extraction_log?.find((e) => e.step === "open-food-facts-match" && e.outcome in MATCH_INFO);

  // Remember the product on this device (name only) for the Home and Profile "opened here" lists.
  const brandName = p.brand?.value ? String(p.brand.value) : null;
  useEffect(() => {
    if (typeof analysis.product_id === "number") recentStore.add({ product_id: analysis.product_id, name, brand: brandName });
  }, [analysis.product_id, name, brandName]);

  return (
    <article className="space-y-6" aria-labelledby="product-title">
      <Breadcrumbs crumbs={[{ label: "Product explorer", href: "/products" }, { label: name }]} />
      {["saved_page", "photo", "manual"].includes(source?.source_type ?? "") ? (
        <div role="status" className="flex gap-3 rounded-2xl border border-[#f1d2a8] bg-[#fdf6ec] px-4 py-3 text-sm text-[#5c3a10]">
          <IconAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#b87422]" />
          <div>
          <p className="font-semibold">User-supplied evidence · not independently verified</p>
          <p className="mt-1">{source.source_type === "saved_page"
            ? "This saved page was parsed locally as uploaded. Its contents may be incomplete or out of date."
            : source.source_type === "photo"
              ? "OCR or image reading can misread packaging. Check the extracted text against the original image."
              : source.extraction_method === "web-search"
                ? "Ingredients and nutrition were found by web search on the page linked below. They are web-sourced and were not checked against the pack."
                : source.extraction_method === "purchase-invoice"
                  ? "Only the name, brand and pack size are known, from a purchase invoice. Nutrition and ingredients are not available yet."
                  : "These product details were entered manually and were not checked against package evidence."}</p>
          </div>
        </div>
      ) : null}

      {/* Product hero: image, identity, pack, price and source first; the score is secondary. */}
      <section className="overflow-hidden rounded-[28px] border border-line bg-surface shadow-[var(--shadow-card)]" aria-label="Product summary">
        <div className="grid grid-cols-1 md:grid-cols-[minmax(0,320px)_minmax(0,1fr)]">
          <div className="border-b border-line bg-ivory/60 p-4 md:border-b-0 md:border-r">
            {safeImageUrl && !imageFailed ? (
              <figure className="overflow-hidden rounded-2xl bg-white">
                <Image
                  src={safeImageUrl}
                  alt={`${name} product image`}
                  width={960}
                  height={540}
                  unoptimized
                  referrerPolicy="no-referrer"
                  className="mx-auto h-56 w-full object-contain p-4 sm:h-64"
                  priority
                  onError={() => setImageFailed(true)}
                />
                <figcaption className="border-t border-line px-3 py-2 text-xs text-muted">
                  Product image from {analysis.extras?.image_source ?? p.image_url?.source ?? "the extracted listing"}.
                </figcaption>
              </figure>
            ) : (
              <div className="flex h-full min-h-24 flex-row items-center justify-center gap-3 rounded-2xl border border-dashed border-slate-300 bg-white/60 p-4 text-center text-sm text-muted md:min-h-44 md:flex-col md:p-6">
                <IconImage className="h-8 w-8 shrink-0 text-slate-300 md:mb-2" />
                <p>Product image not available from this source.</p>
                {imageUrl ? <p className="mt-1 text-xs">Image source: {p.image_url?.source ?? "product listing"}.</p> : null}
              </div>
            )}
          </div>

          <div className="min-w-0 p-5 sm:p-7">
            <div className="flex flex-wrap items-center gap-2">
              {analysis.is_synthetic ? <SyntheticBadge /> : (
                <TrustLabel level={trust} detail={source?.source_reliability ? `Reliability: ${humanize(source.source_reliability)}` : null} />
              )}
              <AnalysisStatusBadge status={analysis.status} />
            </div>
            {p.category?.value ? (
              <p className="mt-4 text-[11px] font-semibold uppercase tracking-[0.14em] text-brand-500">{humanize(String(p.category.value))}</p>
            ) : null}
            <h1 id="product-title" className="mt-1 text-[1.6rem] font-bold leading-tight text-ink sm:text-[2rem]">
              {name}
            </h1>
            <p className="mt-1.5 text-sm text-muted">
              {[p.brand?.value ? String(p.brand.value) : null, packText, variant].filter(Boolean).join(" · ") || "Brand and pack size not found"}
            </p>

            <div className="mt-5 flex flex-wrap items-end gap-x-6 gap-y-3">
              <div>
                <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-muted">Price on this listing</p>
                {price != null ? (
                  <p className="mt-0.5 flex items-baseline gap-2">
                    <span className="font-display text-3xl font-bold tabular-nums text-ink">{formatInr(price)}</span>
                    {mrp != null && mrp > price ? <span className="text-sm text-muted line-through" aria-label={`MRP ${formatInr(mrp)}`}>{formatInr(mrp)}</span> : null}
                  </p>
                ) : (
                  <p className="mt-0.5 text-sm text-muted">Not stated on the source</p>
                )}
              </div>
              <div>
                <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-muted">Unit price</p>
                <p className="mt-0.5 font-display text-lg font-semibold tabular-nums text-ink">
                  {pricePer100 !== null ? `${formatInr(pricePer100)} per 100 ${unit}` : <span className="font-sans text-sm font-normal text-muted">Needs price and pack size</span>}
                </p>
              </div>
            </div>

            <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-line pt-4 text-xs text-muted">
              <FreshnessTag iso={source?.collected_at ?? p.collected_at} />
              {href ? <span>Source <ExternalLink href={href}>{hostOf(href)}</ExternalLink></span> : null}
              {offMatch ? (
                <span className="inline-flex items-center gap-1.5">Open Food Facts cross-check <MatchBadge kind={offMatch.outcome} /></span>
              ) : null}
            </div>

            <div className="mt-5 flex flex-wrap gap-2">
              <a href="#prices" className={`${buttonClass.primary} shrink-0`}>Compare prices</a>
              {showAlternatives ? <a href="#alternatives" className={`${buttonClass.secondary} shrink-0`}>View alternatives</a> : null}
              <a href="#score" className="relative inline-flex min-h-11 shrink-0 items-center gap-2 rounded-full border border-line px-3.5 text-sm text-ink transition hover:border-brand-300">
                <GradeBadge grade={overall.grade} size="sm" />
                <span>
                  {overall.score !== null && overall.score !== undefined ? `Score ${overall.score}/100` : "Not scored"}
                  <span className="sr-only"> (rule-based decision-support score, see breakdown)</span>
                </span>
              </a>
            </div>
          </div>
        </div>

        {/* At a glance: nutrition basis, allergens and claims, straight from the report. */}
        <dl className="grid grid-cols-1 divide-y divide-line border-t border-line sm:grid-cols-3 sm:divide-x sm:divide-y-0">
          <div className="p-4 sm:p-5">
            <dt className="text-[11px] font-medium uppercase tracking-[0.12em] text-muted">Nutrition basis</dt>
            <dd className="mt-1 text-sm text-ink">
              {p.nutrition_basis ? basisLabel(p.nutrition_basis) : "Not stated"}{" "}
              <a href="#nutrition" className="text-forest underline-offset-2 hover:underline">see values</a>
            </dd>
          </div>
          <div className="p-4 sm:p-5">
            <dt className="text-[11px] font-medium uppercase tracking-[0.12em] text-muted">Allergens</dt>
            <dd className="mt-1 text-sm text-ink">
              {allergens.length
                ? <>Contains {allergens.map(humanize).join(", ")}</>
                : hasIngredients ? "None detected in the listed ingredients (check the pack)" : "Not available: no ingredient list"}
            </dd>
          </div>
          <div className="p-4 sm:p-5">
            <dt className="text-[11px] font-medium uppercase tracking-[0.12em] text-muted">Pack claims</dt>
            <dd className="mt-1 text-sm text-ink">
              {claims.length
                ? <>{claims.length} checked{flagged ? <span className="text-[#7a4a12]"> · {flagged} for review</span> : null} <a href="#claims" className="text-forest underline-offset-2 hover:underline">details</a></>
                : "No claims found on the listing"}
            </dd>
          </div>
        </dl>
      </section>

      <Card>
        <details className="group">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-sm font-semibold text-ink">
            <span>All product details, with evidence labels</span>
            <IconChevronRight className="h-4 w-4 text-muted transition group-open:rotate-90" />
          </summary>
        <section className="mt-5" aria-labelledby="overview-heading">
          <h2 id="overview-heading" className="text-xs font-semibold uppercase tracking-[0.12em] text-muted">Product overview</h2>
          <dl className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-4">
            <Field label="Brand" ev={p.brand} />
            <Field label="Category" ev={p.category}>{p.category?.value ? humanize(String(p.category.value)) : null}</Field>
            <Field label="Variant" ev={p.variant ?? { value: null, label: "unknown" }} />
            <Field label="Retailer" ev={p.retailer} />
            <Field label="Product image" ev={p.image_url}>
              {safeImageUrl && !imageFailed ? "Available" : "Not available"}
            </Field>
          </dl>
        </section>
        <section className="mt-5 border-t border-line pt-4" aria-labelledby="commercial-heading">
          <h2 id="commercial-heading" className="text-xs font-semibold uppercase tracking-[0.12em] text-muted">Price and pack details</h2>
          <dl className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-4">
            <Field label="Pack size" ev={p.pack_size}>
              {formatNumber(p.pack_size?.value ?? null)} {p.pack_unit?.value ?? ""}
            </Field>
            <Field label="Units in pack" ev={p.multipack_count} />
            <Field label="Selling price" ev={p.price_inr}>{formatInr(p.price_inr?.value ?? null)}</Field>
            <Field label="MRP" ev={p.mrp_inr}>{formatInr(p.mrp_inr?.value ?? null)}</Field>
            <Field label="Discount" ev={p.discount_percent}>
              {p.discount_percent?.value != null ? `${formatNumber(p.discount_percent.value)}%` : null}
            </Field>
            <Field label="Availability" ev={p.availability}>
              {p.availability?.value ? humanize(String(p.availability.value).split("/").pop() ?? "") : null}
            </Field>
          <Field label={`Price per 100 ${unit}`} ev={null}>
            {pricePer100 !== null ? (
              <>
                {formatInr(pricePer100)} <EvidenceBadge label="derived" source="price ÷ pack size × 100" />
              </>
            ) : (
              <span className="text-muted">Not available (needs price and pack size)</span>
            )}
          </Field>
          </dl>
        </section>
        <section className="mt-5 border-t border-line pt-4" aria-labelledby="source-heading">
          <h2 id="source-heading" className="text-xs font-semibold uppercase tracking-[0.12em] text-muted">Source and extraction</h2>
          <dl className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-4">
            <Field label="Last checked" ev={null}>{formatTimestamp(source?.collected_at ?? p.collected_at)}</Field>
            <Field label="Last verified" ev={null}>
              {source?.last_verified_at ? formatTimestamp(source.last_verified_at) : <span className="text-muted">Not verified</span>}
            </Field>
          </dl>
        </section>
        <div className="mt-5 flex flex-col gap-1 border-t border-line pt-4 text-sm text-slate-700 sm:flex-row sm:flex-wrap sm:gap-x-6">
          <span>
            Source:{" "}
            {href ? <span>{hostOf(href)} (linked above)</span> : <span className="text-muted">{humanize(source?.source_type ?? "unknown")}</span>}
          </span>
          {source?.source_reliability ? <span>Reliability: {humanize(source.source_reliability)}</span> : null}
          {source?.extraction_method ? <span>Extraction: {source.extraction_method}</span> : null}
          <span>Methodology v{analysis.methodology_version}</span>
        </div>
        </details>
      </Card>

      <StatusBanner analysis={analysis} />
      {analysis.status === "insufficient_data" && p.name?.value ? (
        <div className="flex flex-col gap-3 rounded-2xl border border-brand-100 bg-brand-50/60 px-4 py-3 text-sm sm:flex-row sm:items-center sm:justify-between">
          <p className="text-slate-700">
            This page did not give enough nutrition to grade the product. A direct answer searches stored products and
            Open Food Facts for the same product by name.
          </p>
          <Link className={`${buttonClass.primary} shrink-0 !py-2`}
                href={`/analyze?q=${encodeURIComponent(String(p.name.value).split(" - ")[0].slice(0, 80))}#search`}>
            Get a direct answer
          </Link>
        </div>
      ) : null}

      <nav aria-label="Report sections" className="no-scrollbar sticky top-14 z-30 -mx-4 overflow-x-auto border-y border-line bg-canvas/95 px-4 py-2 backdrop-blur sm:mx-0 sm:rounded-full sm:border lg:top-3">
        <ul className="flex gap-1 whitespace-nowrap">
          {SECTIONS.filter((s) => showAlternatives || s.id !== "alternatives").map((s) => (
            <li key={s.id}>
              <a href={`#${s.id}`} className="inline-block rounded-full px-3.5 py-2 text-sm font-medium text-slate-700 transition hover:bg-surface hover:text-forest">
                {s.label}
              </a>
            </li>
          ))}
        </ul>
      </nav>

      <div id="score" className="scroll-mt-32"><ScoreSummary report={report} /></div>
      <div id="explained" className="scroll-mt-32"><AiExplanationPanel productId={analysis.product_id} /></div>
      <div id="nutrition" className="scroll-mt-32"><NutritionTable report={report} /></div>
      <div id="micronutrients" className="scroll-mt-32"><NutrientExtras analysis={analysis} /></div>
      <div id="prices" className="scroll-mt-32"><PricePanel productId={analysis.product_id} packSize={p.pack_size?.value ?? null} packUnit={p.pack_unit?.value ?? null} /></div>
      <div id="ingredients" className="scroll-mt-32"><IngredientExplorer report={report} /></div>
      <div id="claims" className="scroll-mt-32"><ClaimPanel report={report} /></div>
      <div id="quality" className="scroll-mt-32"><DataQuality analysis={analysis} /></div>
      {showAlternatives ? (
        <div id="alternatives" className="scroll-mt-32">
          <AlternativesPanel productId={analysis.product_id} category={p.category?.value ? String(p.category.value) : null} sourceNutrition={report.dimensions.nutrition?.score ?? null} />
          <div className="mt-4"><LocalAlternativesPanel productId={analysis.product_id} /></div>
          <p className="mt-2 text-right text-sm">
            <Link className="text-brand-700 hover:underline" href={`/products/${analysis.product_id}/alternatives`}>
              Open alternatives on their own page
            </Link>
          </p>
        </div>
      ) : null}

      <p className="rounded-[var(--radius-card)] border border-line bg-white p-4 text-sm text-slate-700">
        {report.disclaimer ?? "Consumer decision-support assessment, not a medical or clinical score."}{" "}
        <Link href="/methodology" className="text-brand-700 underline">How scores are calculated</Link>
      </p>
    </article>
  );
}
