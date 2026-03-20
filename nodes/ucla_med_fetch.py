"""
UCLAMedFetch — Fetches news/press releases from UCLA Health via RSS.

Uses the UCLA Newsroom RSS feed (public, no key needed).
Falls back to empty results with an error log if the fetch fails.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED via parent UCLA_DATA timestamp
  - Deferred imports inside function body
  - Graceful error handling with fallback
  - Uses shared http_utils for network calls
"""

import time


class UCLAMedFetch:
    """Fetches UCLA Health & Medical School news via RSS."""

    CATEGORY = "UCLA Daily/Fetchers"
    FUNCTION = "fetch_med_news"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
                "rss_url": ("STRING", {
                    "default": "https://newsroom.ucla.edu/cats/health_+_behavior.xml",
                    "tooltip": "UCLA Health & Behavior RSS feed URL. Change only if feed moves."
                }),
                "max_items": ("INT", {
                    "default": 5,
                    "min": 1,
                    "max": 20,
                    "tooltip": "Maximum number of news items to pull from the feed."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Always re-fetch — live data changes constantly."""
        return time.time()

    _SOURCE = "UCLA Health & Medicine"

    def fetch_med_news(self, ucla_data, rss_url, max_items):
        from .ucla_http_utils import http_get, parse_rss_items, format_segment

        raw_xml = http_get(rss_url)

        if raw_xml is None:
            ucla_data["errors"].append({
                "source": self._SOURCE,
                "error": "Failed to fetch RSS feed",
                "url": rss_url,
            })
            print("[UCLA Daily] Med fetch failed — no data added.")
            return (ucla_data, "")

        items = parse_rss_items(raw_xml, max_items=max_items)

        this_source_events = []
        for item in items:
            event_obj = {
                "source": self._SOURCE,
                "title": item["title"],
                "date": item["pub_date"],
                "url": item["link"],
                "description": item["description"],
                "type": "Press Release / News",
            }
            ucla_data["events"].append(event_obj)
            this_source_events.append(event_obj)

        segment = format_segment(self._SOURCE, this_source_events)
        print(f"[UCLA Daily] Fetched {len(items)} items from medical RSS.")
        return (ucla_data, segment)
