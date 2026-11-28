"use client";

import Link from "next/link";
import { useState } from "react";
import { FreshnessTag, GradeBadge, MatchBadge, SyntheticBadge } from "./badges";
import { Badge, Card, EmptyState, ErrorState, ExternalLink, InfoTip, LoadingState, SectionHeading } from "./ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { formatInr, formatNumber, hostOf, humanize, safeHref } from "@/lib/format";
import { PREFERENCES } from "@/lib/labels";
import type { Alternative, AlternativesResult, Preference } from "@/lib/types";

const PICK_LABELS: { key: "best_match" | "lowest_unit_price" | "best_nutrition"; label: string }[] = [
  { key: "best_match", label: "Best match for this preference" },
  { key: "lowest_unit_price", label: "Lowest price per 100" },
  { key: "best_nutrition", label: "Best nutrition score" },
];

export function PreferenceSelector({ value, onChange }: { value: Preference; onChange: (p: Preference) => void }) {
  return (
    <div role="radiogroup" aria-label="Rank alternatives by" className="flex flex-wrap gap-1.5">
      {PREFERENCES.map((p) => (
        <button
          key={p.id}
          type="button"
          role="radio"
          aria-checked={value === p.id}
          title={p.hint}
          onClick={() => onChange(p.id)}
          className={`min-h-10 rounded-full px-3.5 py-2 text-sm font-medium ring-1 ring-inset transition ${
            value === p.id ? "bg-forest text-white ring-forest" : "bg-white text-slate-700 ring-line hover:bg-brand-50 hover:ring-brand-300"
          }`}
        >
          {p.label}
        </button>
      ))}
    </div>
  );
}

/** How well documented the alternative's own label is, from its transparency score (not a health judgement). */
function evidenceLevel(alt: Alternative): { title: string; meaning: string; tone: "green" | "blue" | "slate" | "violet" } {
  if (alt.is_synthetic) return { title: "Demo data", meaning: "A synthetic demonstration record, not a real product on sale.", tone: "violet" };
  const t = alt.transparency;
  if (t === null || t === undefined) return { title: "Limited evidence", meaning: "Label completeness could not be scored for this product.", tone: "slate" };
  if (t >= 70) return { title: "Well-documented label", meaning: `Transparency score ${t}/100: most core label fields were found.`, tone: "green" };
  if (t >= 40) return { title: "Partly documented", meaning: `Transparency score ${t}/100: some core label fields are missing.`, tone: "blue" };
  return { title: "Limited evidence", meaning: `Transparency score ${t}/100: many core label fields are missing.`, tone: "slate" };
}

function AlternativeItem({ alt, sourceId, category, sourceNutrition }: { alt: Alternative; sourceId: number; category?: string | null; sourceNutrition?: number | null }) {
  const href = safeHref(alt.source_url);
  const ev = evidenceLevel(alt);
  const diff = alt.nutrition != null && sourceNutrition != null ? alt.nutrition - sourceNutrition : null;
  return (
    <li className="rounded-[var(--radius-card)] border border-line bg-surface p-4 transition hover:border-brand-300 hover:shadow-[var(--shadow-card)] sm:p-5">
      <div className="flex items-start gap-3">
        <span className="mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-forest font-display text-xs font-bold text-white" aria-label={`Rank ${alt.rank}`}>
          {alt.rank}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              {category ? <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-brand-500">{humanize(category)}</p> : null}
              <Link href={`/products/${alt.product_id}`} className="font-semibold text-ink hover:text-forest hover:underline">
                {alt.name ?? `Product ${alt.product_id}`}
              </Link>
              {alt.brand ? <p className="text-xs text-muted">{alt.brand}</p> : null}
            </div>
            <div className="flex items-center gap-2">
              {alt.is_synthetic ? <SyntheticBadge /> : null}
              <GradeBadge grade={alt.grade} size="sm" />
              <span className="text-sm font-semibold text-ink">{alt.overall ?? "—"}</span>
            </div>
          </div>

          <dl className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
            <div className="rounded-xl bg-slate-50/80 px-3 py-2">
              <dt className="text-[11px] uppercase tracking-wider text-muted">Unit price</dt>
              <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">{alt.price_per_100 != null ? `${formatInr(alt.price_per_100)} / 100` : "Not recorded"}</dd>
            </div>
            <div className="rounded-xl bg-slate-50/80 px-3 py-2">
              <dt className="text-[11px] uppercase tracking-wider text-muted">Nutrition score</dt>
              <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
                {alt.nutrition ?? "not scored"}
                {diff !== null ? (
                  <span className={`ml-1 text-xs font-medium ${diff > 0 ? "text-forest" : diff < 0 ? "text-[#7a4a12]" : "text-muted"}`}>
                    {diff > 0 ? `+${formatNumber(diff)}` : diff < 0 ? `−${formatNumber(Math.abs(diff))}` : "same"} vs this
                  </span>
                ) : null}
              </dd>
            </div>
            <div className="col-span-2 rounded-xl bg-slate-50/80 px-3 py-2 sm:col-span-1">
              <dt className="text-[11px] uppercase tracking-wider text-muted">Transparency</dt>
              <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">{alt.transparency ?? "not scored"}</dd>
            </div>
          </dl>

          <p className="mt-3 rounded-xl bg-brand-50/70 px-3 py-2 text-sm text-slate-700"><span className="font-semibold text-forest">Why: </span>{alt.rationale}</p>
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            <MatchBadge kind="alternative" />
            <span className="inline-flex items-center gap-1">
              <Badge tone={ev.tone}>{ev.title}</Badge>
              <InfoTip label={`About "${ev.title}"`}>{ev.meaning}</InfoTip>
            </span>
            {alt.matching_attributes?.length ? (
              <span className="flex flex-wrap gap-1.5" aria-label="Matching attributes">
                {alt.matching_attributes.map((m) => (
                  <Badge key={m} tone="teal">{m}</Badge>
                ))}
              </span>
            ) : null}
          </div>
          <p className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
            {href ? <ExternalLink href={href}>{hostOf(href)}</ExternalLink> : null}
            {alt.collected_at ? <FreshnessTag iso={alt.collected_at} /> : null}
            {alt.similarity !== null && alt.similarity !== undefined ? <span>Similarity {formatNumber(alt.similarity, 2)}</span> : null}
            <Link href={`/compare?ids=${sourceId},${alt.product_id}`} className="font-medium text-forest hover:underline">
              Compare side by side
            </Link>
          </p>
        </div>
      </div>
    </li>
  );
}

export function AlternativesPanel({ productId, initialPreference = "balanced", category = null, sourceNutrition = null }: {
  productId: number; initialPreference?: Preference; category?: string | null; sourceNutrition?: number | null;
}) {
  const [preference, setPreference] = useState<Preference>(initialPreference);
  const [state] = useApi((signal) => api.alternatives(productId, preference, 5, signal), [productId, preference]);

  const nameOf = (id: number, data: AlternativesResult) => {
    const a = data.alternatives.find((x) => x.product_id === id);
    return a?.name ?? `Product ${id}`;
  };

  return (
    <Card>
      <section aria-labelledby="alternatives-heading">
        <SectionHeading
          id="alternatives-heading"
          title="Alternatives"
          subtitle="Only stored products in the same category and nutrition basis are considered, from the same shop when the product came from one. Nothing is suggested beyond what the analysis returns."
          action={<PreferenceSelector value={preference} onChange={setPreference} />}
        />
        {state.kind === "loading" ? <LoadingState label="Finding alternatives…" /> : null}
        {state.kind === "error" ? <ErrorState title="Alternatives unavailable" message={state.error.message} code={state.error.code} /> : null}
        {state.kind === "ready" ? (
          <div className="space-y-4">
            <p className="text-xs text-muted">
              {state.data.eligible_count} eligible stored product{state.data.eligible_count === 1 ? "" : "s"}
              {state.data.scope === "same_site" && state.data.site ? ` from ${state.data.site}` : ""} considered · methodology v
              {state.data.methodology_version}
            </p>
            {state.data.message ? (
              <p role="status" className="rounded-xl border border-line bg-slate-50 p-3 text-sm text-slate-700">
                {state.data.message}
              </p>
            ) : null}
            {state.data.picks && PICK_LABELS.some((p) => state.data.picks?.[p.key]) ? (
              <div className="grid gap-3 sm:grid-cols-3">
                {PICK_LABELS.map(({ key, label }) => {
                  const pick = state.data.picks?.[key];
                  return (
                    <div key={key} className="rounded-2xl border border-brand-100 bg-brand-50/70 p-4">
                      <p className="text-xs font-semibold uppercase tracking-[0.1em] text-brand-500">{label}</p>
                      {pick ? (
                        <>
                          <Link href={`/products/${pick.product_id}`} className="mt-1 block font-medium text-ink hover:underline">
                            {pick.name ?? nameOf(pick.product_id, state.data)}
                          </Link>
                          {pick.is_synthetic ? <div className="mt-1"><SyntheticBadge /></div> : null}
                          {pick.reason || pick.rationale ? (
                            <p className="mt-1 text-xs text-slate-700">{pick.reason ?? pick.rationale}</p>
                          ) : null}
                        </>
                      ) : (
                        <p className="mt-1 text-sm text-muted">No pick</p>
                      )}
                    </div>
                  );
                })}
              </div>
            ) : null}
            {state.data.alternatives.length ? (
              <ol className="space-y-3" aria-label="Ranked alternatives">
                {state.data.alternatives.map((a) => (
                  <AlternativeItem key={a.product_id} alt={a} sourceId={productId} category={category} sourceNutrition={sourceNutrition} />
                ))}
              </ol>
            ) : !state.data.message ? (
              <EmptyState title="No suitable alternative is stored for this product yet." />
            ) : null}
            <p className="text-xs text-muted">Ranked by the rule-based scores of stored products. Consumer decision-support, not medical or dietary advice.</p>
          </div>
        ) : null}
      </section>
    </Card>
  );
}
