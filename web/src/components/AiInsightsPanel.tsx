"use client";

import Link from "next/link";
import { useState } from "react";
import { GradeBadge, MatchBadge, TrustLabel } from "./badges";
import { Badge, Card, EmptyState, ErrorState, ExternalLink, LoadingState, SectionHeading, buttonClass } from "./ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { formatTimestamp, hostOf, safeHref } from "@/lib/format";
import type { LocalSuggestion } from "@/lib/types";

const REGION_KEY = "fdi.region";
const FALLBACK_REGIONS = ["India"];

function readRegion(): string {
  try {
    return window.localStorage.getItem(REGION_KEY) || "India";
  } catch {
    return "India";
  }
}

function saveRegion(r: string) {
  try {
    window.localStorage.setItem(REGION_KEY, r);
  } catch {
    /* private mode: the choice simply is not remembered */
  }
}

function AiTag({ model, cached, at }: { model?: string; cached?: boolean; at?: string }) {
  return (
    <p className="mt-3 flex flex-wrap items-center gap-1.5 text-xs text-muted">
      <Badge tone="violet">AI</Badge> {model ? `Written by ${model}` : "AI-generated"}
      {at ? ` · ${formatTimestamp(at)}` : ""}
      {cached ? " · saved copy" : ""}
    </p>
  );
}

/** Plain-language explanation of the stored analysis. The grade and score stay those of the rule-based engine. */
export function AiExplanationPanel({ productId }: { productId: number }) {
  const [refresh, setRefresh] = useState(false);
  const [state] = useApi((signal) => api.aiExplanation(productId, refresh, signal), [productId, refresh]);

  return (
    <Card className="relative overflow-hidden">
      <span aria-hidden="true" className="absolute inset-y-0 left-0 w-1 bg-gold" />
      <section aria-labelledby="ai-explain-heading">
        <SectionHeading
          id="ai-explain-heading"
          title="What this means for you"
          subtitle="An AI explanation of the analysis above. It cannot change the score, and any sentence with a number that is not in the report is removed."
        />
        {state.kind === "loading" ? <LoadingState label="Writing the explanation…" /> : null}
        {state.kind === "error" ? <ErrorState title="Explanation unavailable" message={state.error.message} code={state.error.code} /> : null}
        {state.kind === "ready" && state.data.available === false ? (
          <p role="status" className="rounded-xl border border-line bg-slate-50 p-3 text-sm text-slate-700">{state.data.message}</p>
        ) : null}
        {state.kind === "ready" && state.data.available === true ? (
          <div className="space-y-4 text-sm text-slate-700">
            {state.data.summary ? <p className="leading-relaxed">{state.data.summary}</p> : null}
            {state.data.ingredient_notes?.length ? (
              <div>
                <h3 className="font-semibold text-ink">Ingredients explained</h3>
                <dl className="mt-1 space-y-1.5">
                  {state.data.ingredient_notes.map((n, i) => (
                    <div key={i}><dt className="inline font-medium text-ink">{n.ingredient}: </dt><dd className="inline">{n.note}</dd></div>
                  ))}
                </dl>
              </div>
            ) : null}
            {state.data.caution_for?.length ? (
              <div>
                <h3 className="font-semibold text-ink">Who should be careful</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5">
                  {state.data.caution_for.map((c, i) => <li key={i}><span className="font-medium">{c.group}:</span> {c.reason}</li>)}
                </ul>
              </div>
            ) : null}
            {state.data.claim_notes?.length ? (
              <div>
                <h3 className="font-semibold text-ink">About the pack claims</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5">
                  {state.data.claim_notes.map((c, i) => <li key={i}><span className="font-medium">“{c.claim}”:</span> {c.comment}</li>)}
                </ul>
              </div>
            ) : null}
            {state.data.tips?.length ? (
              <div>
                <h3 className="font-semibold text-ink">Tips</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5">{state.data.tips.map((t, i) => <li key={i}>{t}</li>)}</ul>
              </div>
            ) : null}
            <p className="text-xs text-muted">{state.data.label} Not medical advice.</p>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <AiTag model={state.data.model} cached={state.data.cached} at={state.data.generated_at} />
              {state.data.cached ? (
                <button type="button" className={buttonClass.ghost} onClick={() => setRefresh(true)}>Write it again</button>
              ) : null}
            </div>
          </div>
        ) : null}
      </section>
    </Card>
  );
}

function SuggestionItem({ s, sourceId }: { s: LocalSuggestion; sourceId: number }) {
  const name = s.name ?? "";
  const label = s.brand && !name.toLowerCase().startsWith(s.brand.toLowerCase()) ? `${s.brand} ${name}`.trim() : name || s.brand || "";
  return (
    <li className="rounded-[var(--radius-card)] border border-line bg-surface p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          {s.verified && s.product_id ? (
            <Link href={`/products/${s.product_id}`} className="font-semibold text-ink hover:text-forest hover:underline">{label}</Link>
          ) : (
            <p className="font-semibold text-ink">{label}</p>
          )}
          {s.verified && s.matched_name && s.matched_name.toLowerCase() !== label.toLowerCase() ? (
            <p className="text-xs text-muted">Matched to {s.matched_name}</p>
          ) : null}
        </div>
        <div className="flex items-center gap-2">
          {s.verified ? (
            <>
              <MatchBadge kind="alternative" />
              <GradeBadge grade={s.grade} size="sm" />
              <span className="text-sm font-semibold text-ink">{s.overall ?? "—"}</span>
            </>
          ) : (
            s.idea_only ? (
              <Badge tone="amber" title="Suggested by the AI without a web source, and not found in the stored products or on Open Food Facts">AI idea · not verified</Badge>
            ) : (
              <Badge tone="amber" title="Not found in the stored products or on Open Food Facts, so it has no score here">Not verified</Badge>
            )
          )}
        </div>
      </div>
      {s.why ? <p className="mt-2 text-sm text-slate-700"><span className="font-semibold text-forest">AI says: </span>{s.why}</p> : null}
      {s.verified ? (
        <p className="mt-2 text-xs text-muted">
          {s.better_than_current === true ? "Our own score is higher than this product's." :
            s.better_than_current === false ? "Our own score is not higher than this product's, so it may not be better." :
              "This product could not be compared on overall score."}{" "}
          {s.product_id ? (
            <Link href={`/compare?ids=${sourceId},${s.product_id}`} className="font-medium text-forest hover:underline">Compare side by side</Link>
          ) : null}
        </p>
      ) : (
        <p className="mt-2 text-xs text-muted">Check the pack label before choosing it.</p>
      )}
    </li>
  );
}

/** Products worth checking in the shopper's state, found with Google Search and scored here when found. */
export function LocalAlternativesPanel({ productId }: { productId: number }) {
  const [region, setRegion] = useState(() => (typeof window === "undefined" ? "India" : readRegion()));
  const [asked, setAsked] = useState<string | null>(null);
  const [regions] = useApi((signal) => api.regions(signal), []);
  const [state] = useApi(asked ? (signal) => api.localAlternatives(productId, asked, signal) : null, [productId, asked]);
  const list = regions.kind === "ready" && Array.isArray(regions.data?.regions) ? regions.data.regions : FALLBACK_REGIONS;

  return (
    <Card>
      <section aria-labelledby="local-alt-heading">
        <SectionHeading
          id="local-alt-heading"
          title="Worth checking near you"
          subtitle="AI suggestions found with Google Search for your state. This app scores any it can find; prices and stock are never guessed."
          action={<TrustLabel level="search_estimate" detail="Suggestions with a score were also found among stored products or on Open Food Facts." />}
        />
        <form
          className="flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            saveRegion(region);
            setAsked(region);
          }}
        >
          <label className="min-w-0 flex-1 text-sm sm:flex-none">
            <span className="block text-xs font-medium text-muted">Your state</span>
            <select
              value={region}
              suppressHydrationWarning
              onChange={(e) => setRegion(e.target.value)}
              className="mt-1 block min-h-11 w-full max-w-full rounded-xl border border-line bg-surface px-3 py-2 text-base sm:w-64 sm:text-sm"
            >
              {(list.includes(region) ? list : [region, ...list]).map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
          </label>
          <button type="submit" className={buttonClass.secondary}>Find suggestions</button>
        </form>
        <div className="mt-4">
          {!asked ? <p className="text-sm text-muted">Choose your state and press Find suggestions. Your choice is remembered in this browser only.</p> : null}
          {asked && state.kind === "loading" ? <LoadingState label="Searching for products in your region…" /> : null}
          {asked && state.kind === "error" ? <ErrorState title="Suggestions unavailable" message={state.error.message} code={state.error.code} /> : null}
          {asked && state.kind === "ready" && state.data.available === false ? (
            <p role="status" className="rounded-xl border border-line bg-slate-50 p-3 text-sm text-slate-700">{state.data.message}</p>
          ) : null}
          {asked && state.kind === "ready" && state.data.available === true ? (
            <div className="space-y-3">
              {state.data.concerns?.length ? (
                <p className="text-xs text-muted">Looking for better options on: {state.data.concerns.join(", ")}</p>
              ) : null}
              {state.data.message ? <p role="status" className="text-sm text-slate-700">{state.data.message}</p> : null}
              {state.data.suggestions?.length ? (
                <ul className="space-y-3">
                  {state.data.suggestions.map((s, i) => <SuggestionItem key={i} s={s} sourceId={productId} />)}
                </ul>
              ) : !state.data.message ? <EmptyState title="No suggestions for this region yet." /> : null}
              {state.data.web_sources?.length ? (
                <details className="text-xs text-muted">
                  <summary className="cursor-pointer">Web sources the search used ({state.data.web_sources.length})</summary>
                  <ul className="mt-1 space-y-1">
                    {state.data.web_sources.map((w) => {
                      const href = safeHref(w.url);
                      return <li key={w.url}>{href ? <ExternalLink href={href}>{w.title || hostOf(href)}</ExternalLink> : w.title}</li>;
                    })}
                  </ul>
                </details>
              ) : null}
              <p className="text-xs text-muted">{state.data.label}</p>
              <AiTag model={state.data.model} cached={state.data.cached} at={state.data.generated_at} />
            </div>
          ) : null}
        </div>
      </section>
    </Card>
  );
}
