"""
Event description enrichment.

Fetches og:description / meta description from event detail pages
to replace thin placeholder descriptions with real content.
Uses a simple cache to avoid redundant fetches.
"""

import re
from html import unescape
from .ucla_http_utils import fix_encoding

_cache = {}


def enrich_description(event, min_length=40):
    """
    If event['description'] is thin (< min_length chars), attempt to fetch
    a richer description from the event's URL via og:description meta tag.

    Modifies event dict in place and returns the (possibly updated) description.
    """
    desc = event.get("description", "").strip()
    url = event.get("url", "").strip()

    # Already has a decent description
    if len(desc) >= min_length:
        return desc

    if not url:
        return desc

    # Check cache
    if url in _cache:
        if _cache[url]:
            event["description"] = _cache[url]
        return event.get("description", desc)

    # Fetch the page
    try:
        from nodes.ucla_http_utils import http_get
        html = http_get(url)
        if not html:
            _cache[url] = None
            return desc
    except Exception:
        _cache[url] = None
        return desc

    # Try og:description first, then meta description
    rich_desc = None

    og = re.search(r'property="og:description"\s+content="([^"]+)"', html, re.IGNORECASE)
    if og:
        rich_desc = fix_encoding(unescape(og.group(1)).strip())

    if not rich_desc or len(rich_desc) < min_length:
        md = re.search(r'name="description"\s+content="([^"]+)"', html, re.IGNORECASE)
        if md:
            candidate = fix_encoding(unescape(md.group(1)).strip())
            if len(candidate) >= min_length:
                rich_desc = candidate

    # Also try finding the first substantial paragraph
    if not rich_desc or len(rich_desc) < min_length:
        paras = re.findall(r'<p[^>]*>(.*?)</p>', html, re.DOTALL)
        for p in paras:
            clean = re.sub(r'<[^>]+>', '', p).strip()
            clean = fix_encoding(unescape(clean))
            # Skip navigational/boilerplate
            if len(clean) > 80 and not any(skip in clean.lower() for skip in
                    ["cookie", "javascript", "subscribe", "newsletter", "privacy"]):
                rich_desc = clean
                break

    if rich_desc and len(rich_desc) >= min_length:
        # Truncate very long descriptions
        if len(rich_desc) > 500:
            rich_desc = rich_desc[:497] + "..."
        _cache[url] = rich_desc
        event["description"] = rich_desc
        return rich_desc
    else:
        _cache[url] = None
        return desc
