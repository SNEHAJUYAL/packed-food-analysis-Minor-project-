"use client";

import { useState, type FormEvent } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Card, EmptyState, ErrorState, ExternalLink, LoadingState, Note, SectionHeading, Spinner, buttonClass, inputClass } from "./ui";
import { ApiError, api } from "@/lib/api";
import { FreshnessTag, MatchBadge } from "./badges";
import { PRICE_FRESH_DAYS, ageInDays, formatInr, formatNumber, safeHref } from "@/lib/format";
import { useApi } from "@/lib/useApi";
import type { PriceEvidence, PriceSummary, RetailerPrice } from "@/lib/types";

const EVIDENCE_TONE: Record<PriceEvidence, "green" | "teal" | "amber" | "violet"> = {
  invoice: "green", hand: "teal", unverified: "amber", synthetic: "violet",
};
const EVIDENCE_LABEL: Record<PriceEvidence, string> = {
  invoice: "Invoice-backed", hand: "Entered by hand", unverified: "Unverified", synthetic: "Synthetic demo",
};
const LINE_COLORS = ["#163d2b", "#b87422", "#3c6e9e", "#8a4fa3", "#c0504d", "#4d8f6a", "#6b6b6b", "#a37c2c"];

function day(iso: string | null): string {
  if (!iso) return "date unknown";
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

function TrendArrow({ trend, change, pct }: { trend: string | null; change: number | null; pct: number | null }) {
  if (!trend || change === null) return <span className="text-muted">one observation</span>;
  if (trend === "flat") return <span className="text-muted">no change</span>;
  const up = trend === "up";
  return (
    <span className={up ? "text-[#a3361f]" : "text-forest"}>
      {up ? "▲" : "▼"} {formatInr(Math.abs(change))}{pct !== null ? ` (${up ? "+" : "−"}${formatNumber(Math.abs(pct))}%)` : ""}
    </span>
  );
}

/** Price per 100 g/ml over time, one line per shop. */
function HistoryChart({ data }: { data: PriceSummary }) {
  const shops = Array.from(new Set(data.observations.filter((o) => !o.is_mrp && o.price_per_100 != null).map((o) => o.retailer_label)));
  const byDate = new Map<string, Record<string, number | string>>();
  for (const o of data.observations) {
    if (o.is_mrp || o.price_per_100 == null || !o.observed_at) continue;
    const key = o.observed_at.slice(0, 10);
    const row = byDate.get(key) ?? { date: key };
    row[o.retailer_label] = o.price_per_100;
    byDate.set(key, row);
  }
  const rows = Array.from(byDate.values()).sort((a, b) => String(a.date).localeCompare(String(b.date)));
  if (rows.length < 2) {
    return <Note>Price history needs prices from at least two dates. {rows.length === 1 ? "So far all prices are from one day." : ""}</Note>;
  }
  return (
    <figure aria-label={`Price per ${data.basis} over time`}>
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 4, left: 4 }}>
            <CartesianGrid stroke="#eef1ea" vertical={false} />
            <XAxis dataKey="date" tickFormatter={(d: string) => day(d)} tick={{ fontSize: 11, fill: "#5f6961" }} />
            <YAxis tickFormatter={(v: number) => `₹${v}`} tick={{ fontSize: 11, fill: "#5f6961" }} width={56} />
            <Tooltip formatter={(v) => [`₹${Number(v).toFixed(2)} per ${data.basis}`]} labelFormatter={(d) => day(String(d))} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            {shops.map((s, i) => (
              <Line key={s} type="monotone" dataKey={s} stroke={LINE_COLORS[i % LINE_COLORS.length]} strokeWidth={2}
                    dot={{ r: 3 }} connectNulls isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-1 text-xs text-muted">Price per {data.basis} on each date a price was recorded. The table below lists every observation.</figcaption>
    </figure>
  );
}

function AddPriceForm({ productId, data, onSaved }: { productId: number; data: PriceSummary; onSaved: (d: PriceSummary) => void }) {
  const [retailer, setRetailer] = useState("");
  const [price, setPrice] = useState("");
  const [size, setSize] = useState("");
  const [date, setDate] = useState("");
  const [place, setPlace] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const value = Number(price);
    if (!retailer) return setError("Choose the shop where you saw the price.");
    if (!(value > 0)) return setError("Enter the selling price in rupees.");
    setBusy(true);
    setError(null);
    try {
      const out = await api.addPrice(productId, {
        retailer, price_inr: value, pack_size_text: size.trim() || null,
        observed_at: date ? new Date(`${date}T12:00:00`).toISOString() : null, place: place.trim() || null,
      });
      onSaved(out);
      setPrice("");
      setSaved(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The price could not be saved.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <details className="rounded-2xl border border-line bg-white p-4">
      <summary className="cursor-pointer text-sm font-semibold text-ink">Add a price you saw</summary>
      <p className="mt-2 text-xs text-muted">
        Record a price from the Blinkit, Zepto or Instamart app, a shop shelf or the MRP on the pack. It is saved as a
        hand-entered observation with today’s date unless you choose another.
      </p>
      <form onSubmit={submit} className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <label className="text-xs text-muted">Shop
          <select aria-label="Shop" value={retailer} onChange={(e) => setRetailer(e.target.value)} className={`${inputClass} mt-1`} disabled={busy}>
            <option value="">Choose…</option>
            {Object.entries(data.retailer_options).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label className="text-xs text-muted">Price (₹)
          <input aria-label="Price in rupees" type="number" min="0.01" step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} className={`${inputClass} mt-1`} disabled={busy} />
        </label>
        <label className="text-xs text-muted">Pack size
          <input aria-label="Pack size" placeholder="same as product" value={size} onChange={(e) => setSize(e.target.value)} className={`${inputClass} mt-1`} disabled={busy} />
        </label>
        <label className="text-xs text-muted">Date seen
          <input aria-label="Date seen" type="date" value={date} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setDate(e.target.value)} className={`${inputClass} mt-1`} disabled={busy} />
        </label>
        <label className="text-xs text-muted">City or PIN
          <input aria-label="City or PIN code" value={place} onChange={(e) => setPlace(e.target.value)} className={`${inputClass} mt-1`} disabled={busy} />
        </label>
        <div className="flex items-center gap-3 sm:col-span-2 lg:col-span-5">
          <button type="submit" className={buttonClass.primary} disabled={busy}>
            {busy ? <><Spinner className="h-4 w-4" /> Saving…</> : "Save price"}
          </button>
          {saved && !error ? <span role="status" className="text-sm text-forest">Saved. Value for money was recalculated.</span> : null}
          {error ? <span role="alert" className="text-sm text-[#a3361f]">{error}</span> : null}
        </div>
      </form>
    </details>
  );
}

/**
 * Identity of a shop's price against this product. Every price here was recorded for this product, so it is
 * never an "alternative"; what can differ is the pack. A barcode check per price is not recorded, so
 * "Exact SKU match" is not claimed here.
 */
export function matchKind(r: RetailerPrice, packSize?: number | null, packUnit?: string | null): string {
  if (r.pack_size != null && packSize != null) {
    if (r.pack_unit && packUnit && r.pack_unit !== packUnit) return "different_variant";
    const hi = Math.max(Math.abs(r.pack_size), Math.abs(packSize)) || 1;
    if (Math.abs(r.pack_size - packSize) > 0.02 * hi) return "different_variant";
  }
  if (r.latest_price_per_100 == null) return "unknown_pack";
  return "same_listing";
}

export function PricePanel({ productId, packSize = null, packUnit = null }: { productId: number; packSize?: number | null; packUnit?: string | null }) {
  const [state, retry] = useApi((signal) => api.prices(productId, signal), [productId]);
  const [override, setOverride] = useState<PriceSummary | null>(null);

  if (state.kind === "loading") return <Card><LoadingState label="Loading prices…" lines={2} /></Card>;
  if (state.kind === "error") {
    return <Card><ErrorState title="Prices could not be loaded" message={state.error.message} action={<button type="button" className="underline" onClick={retry}>Try again</button>} /></Card>;
  }
  const raw = override ?? state.data;
  // Tolerate partial bodies (older API, test doubles): missing lists are treated as empty.
  const data: PriceSummary = {
    ...raw,
    basis: raw?.basis ?? "100 g",
    observations: raw?.observations ?? [],
    retailers: raw?.retailers ?? [],
    notes: raw?.notes ?? [],
    retailer_options: raw?.retailer_options ?? {},
  };
  const selling = data.observations.filter((o) => !o.is_mrp);
  // Name a cheapest shop only with two or more comparable, recent prices for the same pack.
  const recentComparable = data.retailers.filter((r) => {
    const age = ageInDays(r.latest_observed_at);
    return r.latest_price_per_100 != null && age !== null && age <= PRICE_FRESH_DAYS && matchKind(r, packSize, packUnit) !== "unknown_pack";
  });
  const lowest = recentComparable.reduce<RetailerPrice | null>(
    (best, r) => (best === null || (r.latest_price_per_100 ?? Infinity) < (best.latest_price_per_100 ?? Infinity) ? r : best), null);
  const cheapestOk = recentComparable.length >= 2 && lowest !== null;

  return (
    <Card>
      <SectionHeading
        id="prices-heading"
        title="Prices across shops"
        subtitle={`Recorded prices for this product at each shop, per ${data.basis}, with when each was seen and how it was evidenced.`}
      />
      <div className="space-y-4">
        {data.notes.map((n) => <Note key={n} tone={data.is_synthetic ? "warn" : "neutral"}>{n}</Note>)}

        {selling.length ? (
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-2xl bg-brand-50/70 p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">Lowest recorded now</p>
              {cheapestOk ? (
                <>
                  <p className="mt-1 text-lg font-semibold text-ink">{lowest?.retailer_label}</p>
                  <p className="text-xs text-muted">{`${formatInr(lowest?.latest_price_per_100)} per ${data.basis}`}, among prices from the last {PRICE_FRESH_DAYS} days</p>
                </>
              ) : (
                <>
                  <p className="mt-1 text-base font-semibold text-ink">Not enough recent prices</p>
                  <p className="text-xs text-muted">A cheapest shop is named only when two or more shops have a comparable price from the last {PRICE_FRESH_DAYS} days.</p>
                </>
              )}
            </div>
            <div className="rounded-2xl bg-slate-50 p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">Price difference between shops</p>
              <p className="mt-1 text-lg font-semibold text-ink">
                {data.spread ? `${formatInr(data.spread.difference_per_100)} per ${data.basis}` : "Needs two shops"}
              </p>
              <p className="text-xs text-muted">{data.spread ? `${data.spread.dearest} costs ${formatNumber(data.spread.difference_percent ?? 0)}% more than ${data.spread.cheapest}` : ""}</p>
            </div>
            <div className="rounded-2xl bg-slate-50 p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">Against its category</p>
              <p className="mt-1 text-lg font-semibold text-ink">
                {data.vs_category ? `${data.vs_category.difference_percent > 0 ? "+" : ""}${formatNumber(data.vs_category.difference_percent)}%` : "No comparison yet"}
              </p>
              <p className="text-xs text-muted">{data.vs_category ? `vs median ${formatInr(data.vs_category.category_median_per_100)} per ${data.basis} of ${data.vs_category.peer_count} stored products` : "Needs priced products in the same category"}</p>
            </div>
          </div>
        ) : (
          <EmptyState title="No price recorded yet">Add a price you saw below to start the comparison.</EmptyState>
        )}

        {data.mrp ? (
          <p className="text-sm text-slate-700">
            MRP on the latest invoice: <strong>{formatInr(data.mrp.price_inr)}</strong> ({day(data.mrp.observed_at)}).
          </p>
        ) : null}

        {data.retailers.length ? (
          <div>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-ink">Latest price at each shop</h3>
              <p className="text-xs text-muted">Same product only. Different pack sizes are flagged; compare them per {data.basis}.</p>
            </div>
            <div className="hidden grid-cols-[1.3fr_1fr_0.9fr_0.9fr_1.1fr_1.2fr] gap-3 border-b border-line px-4 pb-2 text-xs font-medium uppercase tracking-wide text-muted lg:grid" aria-hidden="true">
              <span>Shop</span><span>Price · pack</span><span>Per {data.basis}</span><span>Change</span><span>Seen</span><span>Match and evidence</span>
            </div>
            <ul className="space-y-2.5 lg:space-y-0 lg:divide-y lg:divide-line" aria-label="Latest price at each shop">
              {data.retailers.map((r) => {
                const href = safeHref(r.source_url);
                const kind = matchKind(r, packSize, packUnit);
                return (
                  <li key={r.retailer} className="rounded-2xl border border-line p-4 lg:grid lg:grid-cols-[1.3fr_1fr_0.9fr_0.9fr_1.1fr_1.2fr] lg:items-center lg:gap-3 lg:rounded-none lg:border-0 lg:py-3">
                    <div className="flex items-start justify-between gap-3 lg:block">
                      <p className="font-semibold text-ink">{href ? <ExternalLink href={href}>{r.retailer_label}</ExternalLink> : r.retailer_label}</p>
                      <p className="text-right font-display text-lg font-bold tabular-nums text-ink lg:hidden" aria-hidden="true">
                        {formatInr(r.latest_price_per_100)}<span className="block font-sans text-[11px] font-normal text-muted">per {data.basis}</span>
                      </p>
                    </div>
                    <p className="mt-1 text-sm text-slate-700 lg:mt-0">
                      <span className="sr-only lg:hidden">Price: </span>{formatInr(r.latest_price_inr)}
                      {r.pack_size ? <span className="text-xs text-muted"> · {formatNumber(r.pack_size)} {r.pack_unit}</span> : <span className="text-xs text-muted"> · pack not stated</span>}
                    </p>
                    <p className="hidden tabular-nums text-sm font-semibold text-ink lg:block">{formatInr(r.latest_price_per_100)}</p>
                    <p className="mt-1 text-sm lg:mt-0"><TrendArrow trend={r.trend} change={r.change_inr} pct={r.change_percent} /></p>
                    <p className="mt-1 text-xs text-muted lg:mt-0">
                      {day(r.latest_observed_at)}{r.observations > 1 ? ` · ${r.observations} prices` : ""}
                      <span className="block"><FreshnessTag iso={r.latest_observed_at} prefix="Seen" staleAfterDays={PRICE_FRESH_DAYS} /></span>
                    </p>
                    <span className="mt-2 flex flex-wrap gap-1 lg:mt-0">
                      <MatchBadge kind={kind} />
                      <Badge tone={EVIDENCE_TONE[r.evidence]}>{EVIDENCE_LABEL[r.evidence]}</Badge>
                      {r.outlier ? <Badge tone="amber" title="Far from this product's other prices">Check</Badge> : null}
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>
        ) : null}

        <HistoryChart data={data} />

        {selling.length ? (
          <details className="text-sm">
            <summary className="cursor-pointer font-medium text-ink">Every price observation ({data.observations.length})</summary>
            <ul className="mt-2 space-y-1 text-slate-700">
              {data.observations.map((o) => (
                <li key={o.id}>
                  {day(o.observed_at)} · {o.retailer_label} · {formatInr(o.price_inr)}
                  {o.pack_size ? ` for ${formatNumber(o.pack_size)} ${o.pack_unit}` : ""} · {o.is_mrp ? "MRP" : o.evidence_text}
                  {o.outlier ? " · check" : ""}
                </li>
              ))}
            </ul>
          </details>
        ) : null}

        {!data.is_synthetic ? <AddPriceForm productId={productId} data={data} onSaved={setOverride} /> : null}
      </div>
    </Card>
  );
}
