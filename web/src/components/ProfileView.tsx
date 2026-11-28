"use client";

import Link from "next/link";
import { useState, useSyncExternalStore } from "react";
import { TrustLabel } from "./badges";
import { IconArrowRight, IconBook, IconChart, IconDashboard, IconGrid, IconLeaf } from "./icons";
import { Card, SectionHeading, buttonClass } from "./ui";
import { api } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { TRUST_INFO, type TrustLevel } from "@/lib/labels";
import { recentStore } from "@/lib/recent";
import { useApi } from "@/lib/useApi";

/** Same key the "Worth checking near you" panel reads, so the choice carries over. */
const REGION_KEY = "fdi.region";

function readRegion(): string {
  try {
    return window.localStorage.getItem(REGION_KEY) || "India";
  } catch {
    return "India";
  }
}

function RegionCard() {
  const [regions] = useApi((signal) => api.regions(signal), []);
  const [region, setRegion] = useState(() => (typeof window === "undefined" ? "India" : readRegion()));
  const [saved, setSaved] = useState(false);
  const list = regions.kind === "ready" && Array.isArray(regions.data?.regions) ? regions.data.regions : ["India"];
  return (
    <Card>
      <SectionHeading title="Your state" subtitle="Used for “Worth checking near you” suggestions on product pages." />
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          try {
            window.localStorage.setItem(REGION_KEY, region);
            setSaved(true);
          } catch {
            setSaved(false);
          }
        }}
      >
        <label className="min-w-0 flex-1 text-sm sm:flex-none">
          <span className="block text-xs font-medium text-muted">State</span>
          <select
            value={region}
            suppressHydrationWarning
            onChange={(e) => { setRegion(e.target.value); setSaved(false); }}
            className="mt-1 block w-full rounded-xl border border-line bg-surface px-3 py-2.5 text-sm sm:w-64"
          >
            {(list.includes(region) ? list : [region, ...list]).map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        </label>
        <button type="submit" className={buttonClass.secondary}>Save</button>
        {saved ? <span role="status" className="text-sm text-forest">Saved in this browser.</span> : null}
      </form>
    </Card>
  );
}

function RecentCard() {
  const items = useSyncExternalStore(recentStore.subscribe, recentStore.get, recentStore.server);
  return (
    <Card>
      <SectionHeading
        title="Opened on this device"
        subtitle="Products you opened here, newest first. Prices and scores are always loaded fresh."
        action={items.length ? <button type="button" className={buttonClass.ghost} onClick={() => recentStore.clear()}>Clear list</button> : undefined}
      />
      {items.length ? (
        <ul className="divide-y divide-line">
          {items.map((r) => (
            <li key={r.product_id}>
              <Link href={`/products/${r.product_id}`} className="flex items-center justify-between gap-3 py-3 text-sm hover:text-forest">
                <span className="min-w-0">
                  <span className="block truncate font-medium text-ink">{r.name}</span>
                  <span className="block text-xs text-muted">{r.brand ? `${r.brand} · ` : ""}opened {formatTimestamp(r.viewed_at)}</span>
                </span>
                <IconArrowRight className="h-4 w-4 shrink-0 text-muted" />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">Nothing yet. Products you open will appear here.</p>
      )}
    </Card>
  );
}

const LINKS = [
  { href: "/products", label: "Product explorer", icon: IconGrid },
  { href: "/alternatives", label: "Alternatives", icon: IconLeaf },
  { href: "/dashboard", label: "Dashboard", icon: IconDashboard },
  { href: "/insights", label: "Insights and analytics", icon: IconChart },
  { href: "/methodology", label: "Methodology and limitations", icon: IconBook },
];

export function ProfileView() {
  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
      <div className="min-w-0 space-y-5">
        <RegionCard />
        <RecentCard />
      </div>
      <aside className="space-y-5">
        <Card>
          <SectionHeading title="How to read source labels" />
          <dl className="space-y-3">
            {(Object.keys(TRUST_INFO) as TrustLevel[]).map((k) => (
              <div key={k}>
                <dt><TrustLabel level={k} /></dt>
                <dd className="mt-1 text-xs leading-5 text-muted">{TRUST_INFO[k].meaning}</dd>
              </div>
            ))}
          </dl>
        </Card>
        <Card>
          <ul className="-my-1 divide-y divide-line">
            {LINKS.map(({ href, label, icon: Icon }) => (
              <li key={href}>
                <Link href={href} className="flex items-center gap-3 py-3 text-sm font-medium text-ink hover:text-forest">
                  <Icon className="h-5 w-5 text-forest" />
                  <span className="flex-1">{label}</span>
                  <IconArrowRight className="h-4 w-4 text-muted" />
                </Link>
              </li>
            ))}
          </ul>
        </Card>
        <p className="px-1 text-xs leading-5 text-muted">
          Consumer decision-support, not medical or dietary advice. Speak to a doctor or dietitian about a health condition.
        </p>
      </aside>
    </div>
  );
}
