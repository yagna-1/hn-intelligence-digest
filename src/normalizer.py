from typing import Optional
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode


TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "source", "fbclid", "gclid",
}


def normalize_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None

    parsed = urlparse(url.strip())
    if not parsed.netloc:
        return None

    host = parsed.netloc.removeprefix("www.")
    path = parsed.path.rstrip("/") or "/"

    query = parse_qs(parsed.query, keep_blank_values=False)
    filtered = {
        k: v for k, v in query.items()
        if k.lower() not in TRACKING_PARAMS
    }
    query_str = urlencode(filtered, doseq=True)

    return urlunparse((
        parsed.scheme or "https",
        host,
        path,
        "",
        query_str,
        "",
    ))


def canonical_url(story_url: Optional[str], hn_url: str) -> str:
    return normalize_url(story_url) or hn_url
