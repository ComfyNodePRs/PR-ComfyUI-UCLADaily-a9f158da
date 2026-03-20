"""
UCLAEventbriteFetch — Fetches UCLA-related events from Eventbrite.

Scrapes public Eventbrite search results for UCLA events in the LA area.
Server-rendered HTML with embedded JSON in window.__SERVER_DATA__.

IMPORTANT: Applies a "grain of salt" quality filter to skip parties,
nightlife, MLM/networking mixers, and other non-academic fluff.
Only passes through events that appear to be substantive: lectures,
screenings, exhibitions, academic talks, conferences, workshops, etc.

No API key needed. No external dependencies required.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED for cache busting
  - Deferred imports inside function body
  - Graceful fallback on failure
  - Uses shared http_utils
"""

import time


class UCLAEventbriteFetch:
    """Fetches UCLA-related events from Eventbrite with quality filtering."""

    CATEGORY = "UCLA Daily/Fetchers"
    FUNCTION = "fetch_events"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    _SOURCE = "Eventbrite (UCLA)"

    # --- GRAIN OF SALT FILTER ---
    # Titles/descriptions containing these words get REJECTED.
    # Lowercase matching. Catches parties, nightlife, MLM, promo fluff.
    _REJECT_KEYWORDS = [
        "party", "parties", "nightlife", "club night", "day party",
        "brunch party", "pool party", "rooftop party", "block party",
        "bar crawl", "pub crawl", "happy hour",
        "bottle service", "vip table", "guestlist",
        "hookah", "afterparty", "after party", "rave",
        "dj set", "ladies night", "ladies free",
        "speed dating", "singles mixer", "singles event",
        "mlm", "network marketing", "passive income",
        "crypto meetup", "forex", "dropshipping",
        "free money", "side hustle seminar",
        "bootcamp demo day",  # usually coding bootcamp promo
        "open bar", "drink special",
        "takeover", "spring break", "turn up",
        "mansion party", "yacht party",
        "free w/rsvp", "free here w/rsvp",
        "18+", "21+",
    ]

    # Titles/descriptions containing these words get BOOSTED (always pass).
    # These override reject keywords if both match.
    _ALLOW_KEYWORDS = [
        "lecture", "seminar", "symposium", "colloquium",
        "conference", "workshop", "panel", "talk",
        "screening", "exhibition", "gallery", "museum",
        "research", "academic", "faculty", "professor",
        "department", "school of", "graduate",
        "commencement", "convocation", "ceremony",
        "film", "cinema", "archive", "documentary",
        "concert", "recital", "orchestra", "choir",
        "dance performance", "theater", "theatre",
        "reading", "book launch", "author",
        "open house", "info session", "admissions",
        "alumni", "reunion", "homecoming",
        "hackathon", "science fair",
        "keynote", "inaugural", "distinguished",
        "ucla health", "medical", "clinical",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
                "max_items": ("INT", {
                    "default": 10,
                    "min": 1,
                    "max": 30,
                    "tooltip": "Maximum number of filtered events to include."
                }),
            },
            "optional": {
                "search_url": ("STRING", {
                    "default": "https://www.eventbrite.com/d/ca--culver-city/ucla/",
                    "tooltip": "Eventbrite search URL. Change location or query as needed."
                }),
                "strict_filter": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "True = only allow events matching academic/cultural keywords. False = allow everything except rejected keywords."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    def _passes_filter(self, title, description, strict):
        """
        Grain-of-salt quality filter.
        Returns True if the event should be included.
        """
        blob = (title + " " + description).lower()

        # Check allow-list first — these always pass
        has_allow = any(kw in blob for kw in self._ALLOW_KEYWORDS)
        if has_allow:
            return True

        # Check reject-list
        has_reject = any(kw in blob for kw in self._REJECT_KEYWORDS)
        if has_reject:
            return False

        # In strict mode, events must match at least one allow keyword
        # In loose mode, anything not rejected passes
        if strict:
            return False  # didn't match any allow keyword
        else:
            return True   # not rejected, let it through

    @staticmethod
    def _format_time_range(start_raw, end_raw):
        """Format ISO date strings into 'Sun Apr 20, 7:00 PM – 9:00 PM'."""
        from datetime import datetime
        try:
            # Parse ISO: "2026-04-20T19:00:00" or "2026-04-20"
            for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
                try:
                    start_dt = datetime.strptime(start_raw.strip(), fmt)
                    has_time = "T" in start_raw
                    break
                except ValueError:
                    continue
            else:
                return start_raw or "Upcoming"

            # Format date part
            date_str = start_dt.strftime("%a %b %d")

            if not has_time:
                return date_str

            start_time = start_dt.strftime("%-I:%M %p")

            # Try end time
            if end_raw and end_raw.strip():
                for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
                    try:
                        end_dt = datetime.strptime(end_raw.strip(), fmt)
                        end_time = end_dt.strftime("%-I:%M %p")
                        # Same day? Just show time range
                        if start_dt.date() == end_dt.date():
                            return f"{date_str}, {start_time} – {end_time}"
                        else:
                            end_date = end_dt.strftime("%a %b %d")
                            return f"{date_str} {start_time} – {end_date} {end_time}"
                    except ValueError:
                        continue

            return f"{date_str}, {start_time}"
        except Exception:
            return start_raw or "Upcoming"

    def fetch_events(self, ucla_data, max_items, search_url="", strict_filter=True):
        from .ucla_http_utils import http_get, format_segment
        import re
        import json as _json

        url = search_url.strip() if search_url and search_url.strip() else "https://www.eventbrite.com/d/ca--culver-city/ucla/"

        html = http_get(url)

        if html is None:
            ucla_data["errors"].append({
                "source": self._SOURCE,
                "error": "Failed to fetch Eventbrite search page",
                "url": url,
            })
            print("[UCLA Daily] Eventbrite fetch failed — no data added.")
            return (ucla_data, "")

        # --- Strategy 1: Parse embedded __SERVER_DATA__ JSON ---
        events_found = []
        try:
            # Eventbrite embeds full event data in window.__SERVER_DATA__
            match = re.search(r'window\.__SERVER_DATA__\s*=\s*({.*?});', html, re.DOTALL)
            if match:
                server_data = _json.loads(match.group(1))
                # Navigate the nested structure to find events
                search_data = server_data.get("search_data", server_data)
                event_list = (
                    search_data.get("events", {}).get("results", [])
                    or search_data.get("results", [])
                )
                for evt in event_list:
                    name = evt.get("name", "")
                    desc = evt.get("summary", "") or evt.get("description", "")
                    evt_url = evt.get("url", "")

                    # Start time — try multiple JSON paths
                    start_raw = (evt.get("start_date", "")
                                 or evt.get("start", {}).get("local", "")
                                 if isinstance(evt.get("start"), dict) else evt.get("start_date", ""))
                    # End time
                    end_raw = (evt.get("end_date", "")
                               or evt.get("end", {}).get("local", "")
                               if isinstance(evt.get("end"), dict) else evt.get("end_date", ""))

                    venue = evt.get("primary_venue", {}).get("name", "") if isinstance(evt.get("primary_venue"), dict) else ""

                    # Format into human-readable date + time range
                    date_display = self._format_time_range(start_raw, end_raw)

                    if name:
                        events_found.append({
                            "title": name,
                            "description": desc[:300] + "..." if len(desc) > 300 else desc,
                            "url": evt_url,
                            "date": date_display,
                            "venue": venue,
                        })
        except (_json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"[UCLA Daily] Eventbrite JSON parse failed: {e}")

        # --- Strategy 2: Fallback to link scraping if JSON failed ---
        if not events_found:
            pattern = re.compile(
                r'<a[^>]*href=["\']([^"\']*eventbrite\.com/e/[^"\']+)["\'][^>]*>',
                re.IGNORECASE
            )
            title_pattern = re.compile(
                r'<a[^>]*href=["\']([^"\']*eventbrite\.com/e/[^"\']+)["\'][^>]*>(.*?)</a>',
                re.IGNORECASE | re.DOTALL
            )
            seen_urls = set()
            for href, raw_title in title_pattern.findall(html):
                title = re.sub(r'<[^>]+>', '', raw_title).strip()
                if not title or len(title) < 10 or href in seen_urls:
                    continue
                seen_urls.add(href)
                events_found.append({
                    "title": title,
                    "description": "",
                    "url": href,
                    "date": "Upcoming",
                    "venue": "",
                })

        # --- Apply grain-of-salt filter ---
        passed = 0
        rejected = 0
        this_source_events = []
        for evt in events_found:
            if passed >= max_items:
                break

            if self._passes_filter(evt["title"], evt["description"], strict_filter):
                desc_parts = [evt["description"]] if evt["description"] else []
                if evt["venue"]:
                    desc_parts.append(f"Venue: {evt['venue']}")

                event_obj = {
                    "source": self._SOURCE,
                    "title": evt["title"],
                    "date": evt["date"] if evt["date"] else "Upcoming",
                    "url": evt["url"],
                    "description": " | ".join(desc_parts) if desc_parts else "UCLA-related event on Eventbrite.",
                    "type": "Community / Event",
                    "location": evt.get("venue", ""),
                }
                ucla_data["events"].append(event_obj)
                this_source_events.append(event_obj)
                passed += 1
            else:
                rejected += 1

        segment = format_segment(self._SOURCE, this_source_events)
        print(f"[UCLA Daily] Eventbrite: {passed} events passed filter, {rejected} rejected.")
        return (ucla_data, segment)
