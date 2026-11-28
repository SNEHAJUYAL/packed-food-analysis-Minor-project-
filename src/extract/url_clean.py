"""Canonicalise a product URL before it is fetched, cached or stored.

Two links to the same product often differ only by tracking parameters (``utm_*``, ``gclid`` …), a
fragment, a default port or host casing. Cleaning the URL means the same product is not fetched, cached
or stored twice, and the stored ``source_url`` carries no tracking noise. This is a pure string transform:
no DNS, no HTTP, no reordering of path segments (the path identifies the product and is left untouched).
"""
from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Tracking / analytics parameters that never change which product a page shows.
_TRACKING_EXACT = {
    "gclid", "gclsrc", "dclid", "fbclid", "msclkid", "twclid", "yclid", "igshid", "mc_cid", "mc_eid",
    "_ga", "_gl", "ref", "ref_src", "refsource", "ref_", "source", "cmpid", "campaign", "spm",
    "scm", "mkt_tok", "pk_campaign", "pk_kwd", "piwik_campaign", "piwik_kwd", "ns_source", "ns_campaign",
    "s_kwcid", "gbraid", "wbraid", "vero_id", "vero_conv", "oly_anon_id", "oly_enc_id", "campaignid",
    "adgroupid", "affid", "affiliateid", "tag", "ascsubtag", "psc", "th",
}
_TRACKING_PREFIXES = ("utm_",)


def _is_tracking(key: str) -> bool:
    k = key.lower()
    return k in _TRACKING_EXACT or any(k.startswith(p) for p in _TRACKING_PREFIXES)


def strip_tracking_params(query: str) -> str:
    """Drop tracking parameters from a query string, keeping the order of the rest."""
    kept = [(k, v) for k, v in parse_qsl(query, keep_blank_values=True) if not _is_tracking(k)]
    return urlencode(kept)


def canonicalize_url(url: str) -> str:
    """Return a cleaned, equivalent URL. Raises nothing: an unparseable string is returned stripped only.

    - lowercases the scheme and host, drops a trailing dot on the host
    - removes the fragment (``#...``) and any ``user:pass@`` userinfo
    - removes a default port (80 for http, 443 for https)
    - removes tracking query parameters, keeping the others in order
    - trims surrounding whitespace
    """
    if not isinstance(url, str):
        return url
    raw = url.strip()
    try:
        parts = urlsplit(raw)
    except ValueError:
        return raw
    if not parts.scheme or not parts.hostname:
        return raw
    scheme = parts.scheme.lower()
    host = parts.hostname.rstrip(".").lower()
    netloc = host
    default_port = {"http": 80, "https": 443}.get(scheme)
    if parts.port and parts.port != default_port:
        netloc = f"{host}:{parts.port}"
    query = strip_tracking_params(parts.query)
    return urlunsplit((scheme, netloc, parts.path, query, ""))
