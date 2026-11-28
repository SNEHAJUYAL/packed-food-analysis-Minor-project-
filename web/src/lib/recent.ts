/**
 * Products opened on this device, newest first. Kept in localStorage only: nothing is sent to the API,
 * and it holds identifiers and display names, never prices or scores (those always come fresh from the API).
 */
const KEY = "fdi.recent.viewed";
const MAX = 12;

export interface RecentItem {
  product_id: number;
  name: string;
  brand: string | null;
  viewed_at: string;
}

const listeners = new Set<() => void>();
let cache: RecentItem[] | null = null;
const EMPTY: RecentItem[] = [];

function read(): RecentItem[] {
  try {
    const raw = window.localStorage.getItem(KEY);
    const list = raw ? (JSON.parse(raw) as unknown) : [];
    return Array.isArray(list)
      ? list.filter((x): x is RecentItem => typeof x?.product_id === "number" && typeof x?.name === "string")
      : [];
  } catch {
    return [];
  }
}

export const recentStore = {
  subscribe(cb: () => void) {
    const onStorage = () => {
      cache = null;
      cb();
    };
    listeners.add(cb);
    window.addEventListener("storage", onStorage);
    return () => {
      listeners.delete(cb);
      window.removeEventListener("storage", onStorage);
    };
  },
  get(): RecentItem[] {
    if (cache === null) cache = read();
    return cache;
  },
  server(): RecentItem[] {
    return EMPTY;
  },
  add(item: Omit<RecentItem, "viewed_at">) {
    const next = [{ ...item, viewed_at: new Date().toISOString() }, ...read().filter((r) => r.product_id !== item.product_id)].slice(0, MAX);
    try {
      window.localStorage.setItem(KEY, JSON.stringify(next));
    } catch {
      /* storage unavailable: the list lasts until reload */
    }
    cache = next;
    listeners.forEach((l) => l());
  },
  clear() {
    try {
      window.localStorage.removeItem(KEY);
    } catch {
      /* nothing stored */
    }
    cache = [];
    listeners.forEach((l) => l());
  },
};
