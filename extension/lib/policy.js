// Site policy lookup. The policy itself lives on the backend (GET /api/extension/site-policy) so it can
// change without a new extension release.

export const POLICY_TTL_MS = 60 * 60 * 1000;

export function hostOf(url) {
  try {
    const u = new URL(url);
    if (u.protocol !== "https:" && u.protocol !== "http:") return null;
    return u.hostname.toLowerCase().replace(/\.$/, "").replace(/^www\./, "");
  } catch {
    return null;
  }
}

/** Entry for a host; subdomains follow their parent; unknown hosts get the default (user_entry). */
export function policyFor(policy, host) {
  if (host) {
    for (const site of policy.sites || []) {
      if (host === site.host || host.endsWith("." + site.host)) return site;
    }
  }
  return { host, mode: policy.default_mode || "user_entry", retailer: null,
           reason: policy.default_reason || "Type the values you see.", terms_url: null };
}

/** The fallback when the backend cannot be reached: never read a page without a policy that allows it. */
export const OFFLINE_POLICY = { policy_version: null, default_mode: "user_entry",
  default_reason: "The site policy could not be loaded, so the extension only lets you type what you see.",
  sites: [] };
