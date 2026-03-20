"""
ucla_http_utils — Shared HTTP helper for UCLADaily nodes.

Self-contained. No external dependencies required.
Tries `requests` first (better error handling), falls back to urllib (always available).
All heavy imports are deferred inside functions to prevent boot crashes.

Survival guide rules applied:
  - Only stdlib at module scope
  - Graceful degradation on network failure
  - Timeout protection
"""


def http_get(url, headers=None, timeout=12, decode="utf-8"):
    """
    Fetch a URL and return the response body as a string.
    Returns None on any failure (network, timeout, HTTP error).
    """
    _headers = {"User-Agent": "ComfyUI-UCLADaily/1.0"}
    if headers:
        _headers.update(headers)

    # Try requests first (if installed)
    try:
        import requests as _req
        resp = _req.get(url, headers=_headers, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except ImportError:
        pass
    except Exception as e:
        print(f"[UCLA Daily] requests failed for {url}: {e}")

    # Fallback: urllib (always available in stdlib)
    try:
        import urllib.request
        req = urllib.request.Request(url, headers=_headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode(decode)
    except Exception as e:
        print(f"[UCLA Daily] urllib also failed for {url}: {e}")

    return None


def http_get_json(url, headers=None, timeout=12):
    """
    Fetch a URL and parse the response as JSON.
    Returns None on any failure.
    """
    import json
    raw = http_get(url, headers=headers, timeout=timeout)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError) as e:
        print(f"[UCLA Daily] JSON parse failed for {url}: {e}")
        return None


def parse_rss_items(xml_text, max_items=10):
    """
    Parse RSS XML and return a list of dicts with title, link, pubDate, description.
    Returns empty list on parse failure.
    """
    import xml.etree.ElementTree as ET

    items = []
    try:
        root = ET.fromstring(xml_text)
        for item in root.findall('.//item'):
            if len(items) >= max_items:
                break

            title = fix_encoding((item.findtext('title') or '').strip())
            link = (item.findtext('link') or '').strip()
            pub_date = (item.findtext('pubDate') or '').strip()
            desc = fix_encoding((item.findtext('description') or '').strip())

            # Strip HTML tags from description
            desc = _strip_html(desc)

            if title:
                items.append({
                    "title": title,
                    "link": link,
                    "pub_date": pub_date,
                    "description": desc[:300] + "..." if len(desc) > 300 else desc,
                })
    except ET.ParseError as e:
        print(f"[UCLA Daily] RSS parse error: {e}")

    return items


def extract_event_links(html_text, base_url, max_items=10,
                        path_keywords=None, min_title_len=8):
    """
    Extract event-like links from raw HTML using regex.
    Filters by URL path keywords, minimum title length, and
    excludes common navigation/generic link text.
    Returns list of dicts with title and url.

    For production, consider BeautifulSoup — but this keeps
    the node pack dependency-free.
    """
    import re

    if path_keywords is None:
        path_keywords = ["event", "screening", "calendar", "exhibit",
                         "performance", "concert", "lecture", "workshop"]

    # Common nav/UI link text to skip — these aren't real event titles
    _NAV_BLACKLIST = {
        "events", "upcoming events", "past events", "calendar",
        "exhibitions", "programs", "upcoming programs", "all events",
        "view all", "see all", "read more", "learn more", "more info",
        "touring series", "about", "contact", "home", "menu",
        "search", "subscribe", "donate", "visit", "plan your visit",
        "hours", "directions", "accessibility", "shop",
        "previous events", "next events", "load more",
        "older events", "newer events", "back to events",
        "export .ics file", "export outlook .ics file",
        "add to calendar", "google calendar", "ical export",
    }

    pattern = re.compile(
        r'<a[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
        re.IGNORECASE | re.DOTALL
    )
    matches = pattern.findall(html_text)

    results = []
    seen_titles = set()
    seen_urls = set()

    for href, raw_title in matches:
        # Clean title of nested tags and fix encoding
        title = fix_encoding(re.sub(r'<[^>]+>', '', raw_title).strip())

        if not title or len(title) < min_title_len:
            continue

        title_lower = title.lower().strip()

        # Skip nav/generic links
        if title_lower in _NAV_BLACKLIST:
            continue

        if title_lower in seen_titles:
            continue

        # Normalize URL
        if href.startswith('/'):
            href = base_url.rstrip('/') + href

        # Skip if we've already captured this URL
        if href in seen_urls:
            continue

        # Filter: URL path should contain at least one keyword
        href_lower = href.lower()
        if not any(kw in href_lower for kw in path_keywords):
            continue

        # Skip links that are just category/index pages (end with / or have no slug)
        path_part = href_lower.replace(base_url.lower(), "").strip("/")
        if not path_part or "/" not in path_part:
            # Single-segment paths like "/events/" are likely nav, not specific events
            # Allow if the title is long enough to be a real event name
            if len(title) < 20:
                continue

        seen_titles.add(title_lower)
        seen_urls.add(href)
        results.append({"title": title, "url": href})

        if len(results) >= max_items:
            break

    return results


def fix_encoding(text):
    """
    Fix mojibake / curly-quote artifacts that appear when UTF-8 bytes are
    decoded as latin-1 (or vice versa).  Common in RSS feeds.

    Examples fixed:
      â\x80\x9c / â\x80\x9d  →  " "   (curly double quotes)
      â\x80\x98 / â\x80\x99  →  ' '   (curly single quotes)
      â\x80\x94               →  —     (em dash)
      â\x80\x93               →  –     (en dash)
      â\x80¦                  →  …     (ellipsis)
    """
    if not text:
        return text
    # Try re-encoding as latin-1 → decoding as utf-8 (fixes classic mojibake)
    try:
        fixed = text.encode('latin-1').decode('utf-8')
        return fixed
    except (UnicodeDecodeError, UnicodeEncodeError):
        pass
    # Fallback: manual replacement of the most common mojibake patterns
    replacements = [
        ('\u00e2\u0080\u009c', '\u201c'),  # "
        ('\u00e2\u0080\u009d', '\u201d'),  # "
        ('\u00e2\u0080\u0098', '\u2018'),  # '
        ('\u00e2\u0080\u0099', '\u2019'),  # '
        ('\u00e2\u0080\u0094', '\u2014'),  # —
        ('\u00e2\u0080\u0093', '\u2013'),  # –
        ('\u00e2\u0080\u00a6', '\u2026'),  # …
        ('â\x80\x9c', '"'), ('â\x80\x9d', '"'),
        ('â\x80\x98', "'"), ('â\x80\x99', "'"),
        ('â\x80\x94', '—'), ('â\x80\x93', '–'),
        ('â\x80¦', '…'),
        ('â€œ', '"'), ('â€\x9d', '"'), ('â€™', "'"), ('â€˜', "'"),
        ('â€"', '—'), ('â€"', '–'), ('â€¦', '…'),
    ]
    for bad, good in replacements:
        text = text.replace(bad, good)
    return text


def _strip_html(text):
    """Remove HTML tags from a string."""
    import re
    return re.sub(r'<[^>]+>', '', text).strip()


def format_segment(source_name, events, style="brief"):
    """
    Format a list of event dicts from a single source into a standalone
    text segment. Used by fetcher nodes for their per-source STRING output.

    This keeps each source's events as a self-contained block that can be
    independently routed to narration, TTS, and video pipelines without
    getting munged with other sources.

    Args:
        source_name: Human-readable source label
        events: List of event dicts (title, date, description, url, type)
        style: "brief" (compact) or "narration" (LLM/TTS-ready prose)

    Returns:
        Formatted text string for this source's events.
    """
    if not events:
        return ""

    lines = []

    if style == "narration":
        # Prose-ready format for feeding into LLM narrator / TTS
        lines.append(f"From {source_name}:")
        for evt in events:
            title = evt.get("title", "").strip()
            desc = evt.get("description", "").strip()
            date = evt.get("date", "")
            if desc:
                lines.append(f"{title}. {desc}")
            else:
                lines.append(f"{title}.")
    else:
        # Brief structured format
        # Fields: title | date | type | location (if available)
        lines.append(f"[{source_name}]")
        for i, evt in enumerate(events):
            title = evt.get("title", "").strip()
            date = evt.get("date", "TBD")
            evt_type = evt.get("type", "")
            location = evt.get("location", "").strip()
            if location:
                lines.append(f"  {i+1}. {title} ({date}) [{evt_type}] @{location}")
            else:
                lines.append(f"  {i+1}. {title} ({date}) [{evt_type}]")

    return "\n".join(lines)
