"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState, useSyncExternalStore, type FormEvent } from "react";
import { FreshnessTag, GradeBadge, TrustLabel } from "./badges";
import { LogoMark } from "./Brand";
import { IconArrowRight, IconCamera, IconClock, IconColumns, IconLink, IconSearch } from "./icons";
import { Skeleton } from "./ui";
import { api } from "@/lib/api";
import { formatInr, humanize } from "@/lib/format";
import { sourceTrust } from "@/lib/labels";
import { recentStore } from "@/lib/recent";
import { useApi } from "@/lib/useApi";
import type { ProductSummary } from "@/lib/types";

/** Search box: product name or brand goes to the existing search on /analyze, which runs it at once. */
function HomeSearch() {
  const router = useRouter();
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  function submit(e: FormEvent) {
    e.preventDefault();
    const q = text.trim();
    if (/^https?:\/\//i.test(q)) {
      router.push(`/analyze?url=${encodeURIComponent(q)}&run=1`);
      return;
    }
    if (q.length < 2) {
      setError("Type at least two letters of a product or brand.");
      return;
    }
    setError(null);
    router.push(`/analyze?q=${encodeURIComponent(q.slice(0, 100))}#search`);
  }
  return (
    <form onSubmit={submit} role="search" noValidate>
      <label htmlFor="home-search" className="sr-only">Search a product or brand, or paste a product link</label>
      <div className="flex items-center gap-2 rounded-full border border-line bg-surface p-1.5 pl-4 shadow-[var(--shadow-card)] focus-within:border-brand-500 focus-within:ring-4 focus-within:ring-brand-100">
        <IconSearch className="h-5 w-5 shrink-0 text-muted" />
        <input
          id="home-search"
          type="search"
          enterKeyHint="search"
          autoComplete="off"
          placeholder="Product, brand or link"
          value={text}
          onChange={(e) => setText(e.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? "home-search-error" : undefined}
          className="min-w-0 flex-1 bg-transparent py-2.5 text-base text-ink placeholder:text-slate-400 focus:outline-none"
        />
        <button type="submit" className="inline-flex h-11 shrink-0 items-center gap-1.5 rounded-full bg-forest px-5 text-sm font-semibold text-white transition hover:bg-deep">
          Search
        </button>
      </div>
      {error ? <p id="home-search-error" role="alert" className="mt-2 pl-4 text-sm font-medium text-[#8f3530]">{error}</p> : null}
    </form>
  );
}

function ActionTile({ href, icon: Icon, title, body }: { href: string; icon: typeof IconLink; title: string; body: string }) {
  return (
    <Link
      href={href}
      className="group flex min-h-[132px] flex-col justify-between rounded-[var(--radius-card)] border border-line bg-surface p-4 transition hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-[var(--shadow-card)]"
    >
      <span aria-hidden="true" className="flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-50 text-forest transition group-hover:bg-forest group-hover:text-ivory">
        <Icon className="h-5 w-5" />
      </span>
      <span>
        <span className="block text-[15px] font-semibold text-ink">{title}</span>
        <span className="mt-0.5 block text-xs leading-5 text-muted">{body}</span>
      </span>
    </Link>
  );
}

function ProductCard({ p }: { p: ProductSummary }) {
  return (
    <li className="w-[232px] shrink-0 snap-start sm:w-auto">
      <Link
        href={`/products/${p.product_id}`}
        className="flex h-full flex-col rounded-[var(--radius-card)] border border-line bg-surface p-4 transition hover:border-brand-300 hover:shadow-[var(--shadow-card)]"
      >
        <span className="flex items-start justify-between gap-2">
          <span className="min-w-0">
            <span className="block text-[11px] font-medium uppercase tracking-[0.12em] text-muted">{p.category ? humanize(p.category) : "Uncategorised"}</span>
            <span className="mt-1 line-clamp-2 block text-sm font-semibold leading-snug text-ink">{p.name ?? `Product ${p.product_id}`}</span>
            {p.brand ? <span className="mt-0.5 block truncate text-xs text-muted">{p.brand}</span> : null}
          </span>
          <GradeBadge grade={p.grade} size="sm" />
        </span>
        <span className="mt-4 flex items-end justify-between gap-2">
          <span>
            <span className="block font-display text-lg font-bold tabular-nums text-ink">{p.price_per_100 != null ? formatInr(p.price_per_100) : "—"}</span>
            <span className="block text-[11px] text-muted">{p.price_per_100 != null ? `per 100 ${p.pack_unit ?? "g"}` : "no unit price yet"}</span>
          </span>
        </span>
        <span className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 border-t border-line pt-3">
          <TrustLabel level={sourceTrust({ source_type: p.source_type }, p.is_synthetic)} />
          <FreshnessTag iso={p.collected_at} prefix="" />
        </span>
      </Link>
    </li>
  );
}

/** Newest stored analyses by collection date: real API data, nothing filled in when the list is empty. */
function RecentlyAnalysed() {
  const [state, retry] = useApi((signal) => api.listProducts({ limit: 200 }, signal), []);
  const items = useMemo(() => {
    if (state.kind !== "ready") return [];
    return [...(state.data.products ?? [])]
      .sort((a, b) => String(b.collected_at ?? "").localeCompare(String(a.collected_at ?? "")))
      .slice(0, 8);
  }, [state]);

  return (
    <section aria-labelledby="recent-heading">
      <div className="mb-3 flex items-end justify-between gap-3">
        <div>
          <h2 id="recent-heading" className="text-lg font-semibold text-ink">Recently analysed</h2>
          <p className="text-xs text-muted">Newest stored products, by the date their data was collected.</p>
        </div>
        <Link href="/products" className="inline-flex shrink-0 items-center gap-1 text-sm font-medium text-forest hover:underline">
          See all <IconArrowRight className="h-4 w-4" />
        </Link>
      </div>
      {state.kind === "loading" ? (
        <ul className="flex gap-3 overflow-hidden" aria-hidden="true">
          {[0, 1, 2].map((i) => <li key={i} className="w-[232px] shrink-0"><Skeleton className="h-44 w-full rounded-[var(--radius-card)]" /></li>)}
        </ul>
      ) : null}
      {state.kind === "error" ? (
        <p role="status" className="rounded-2xl border border-line bg-surface p-4 text-sm text-slate-700">
          Stored products could not be loaded ({state.error.message}).{" "}
          <button type="button" onClick={retry} className="font-medium text-forest underline">Try again</button>
        </p>
      ) : null}
      {state.kind === "ready" && items.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-slate-300 bg-surface/70 p-5 text-sm text-muted">
          No products have been analysed yet. Search for one or paste a product link to start.
        </p>
      ) : null}
      {items.length ? (
        <ul className="no-scrollbar -mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-1 sm:mx-0 sm:grid sm:grid-cols-2 sm:overflow-visible sm:px-0 lg:grid-cols-4">
          {items.map((p) => <ProductCard key={p.product_id} p={p} />)}
        </ul>
      ) : null}
    </section>
  );
}

function ViewedHere() {
  const items = useSyncExternalStore(recentStore.subscribe, recentStore.get, recentStore.server);
  if (!items.length) return null;
  return (
    <section aria-labelledby="viewed-heading">
      <h2 id="viewed-heading" className="mb-3 flex items-center gap-2 text-sm font-semibold text-ink">
        <IconClock className="h-4 w-4 text-muted" /> Opened on this device
      </h2>
      <ul className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto px-4 sm:mx-0 sm:flex-wrap sm:px-0">
        {items.slice(0, 6).map((r) => (
          <li key={r.product_id} className="shrink-0">
            <Link href={`/products/${r.product_id}`} className="inline-flex max-w-[16rem] items-center gap-2 rounded-full border border-line bg-surface px-3.5 py-2 text-sm text-ink transition hover:border-brand-300">
              <span className="truncate">{r.brand ? `${r.brand} · ` : ""}{r.name}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Consumer home: search, paste a link, scan a pack, recent products, compare. */
export function HomeScreen() {
  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <header className="space-y-5 pt-1">
        <div className="hidden items-center gap-3 lg:flex">
          <LogoMark size={40} />
          <span className="text-xs font-semibold uppercase tracking-[0.16em] text-brand-500">Food Intelligence</span>
        </div>
        <div>
          <h1 className="text-[1.75rem] font-extrabold leading-[1.12] text-ink sm:text-4xl">
            Know what is in the pack,<br className="hidden sm:block" /> <span className="text-forest">before you buy it.</span>
          </h1>
          <p className="mt-2 max-w-xl text-sm leading-6 text-muted sm:text-[15px]">
            Nutrition per 100 g, ingredient and claim checks, recorded prices across shops and alternatives, each with its source.
          </p>
        </div>
        <HomeSearch />
      </header>

      <section aria-label="Start an analysis" className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <ActionTile href="/analyze#url" icon={IconLink} title="Paste a link" body="A product page from a shop or brand site" />
        <ActionTile href="/analyze#packaging-image-upload" icon={IconCamera} title="Scan packaging" body="Upload a photo of the label" />
        <div className="col-span-2 sm:col-span-1">
          <Link
            href="/compare"
            className="flex h-full min-h-[132px] flex-col justify-between rounded-[var(--radius-card)] bg-forest p-4 text-ivory transition hover:bg-deep"
          >
            <span aria-hidden="true" className="flex h-11 w-11 items-center justify-center rounded-2xl bg-white/10 text-gold">
              <IconColumns className="h-5 w-5" />
            </span>
            <span className="flex items-end justify-between gap-2">
              <span>
                <span className="block text-[15px] font-semibold text-white">Compare products</span>
                <span className="mt-0.5 block text-xs leading-5 text-sage">Side by side, per 100 g/ml</span>
              </span>
              <IconArrowRight className="h-5 w-5 shrink-0 text-sage" />
            </span>
          </Link>
        </div>
      </section>

      <ViewedHere />
      <RecentlyAnalysed />
    </div>
  );
}
