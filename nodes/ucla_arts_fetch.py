"""
UCLAArtsFetch — Fetches UCLA Arts content via the Newsroom Arts+Culture RSS feed.

The arts.ucla.edu events page is JavaScript-rendered, making it impossible
to scrape with regex/stdlib alone. Instead, this node pulls from the UCLA
Newsroom's "Arts & Culture" RSS feed, which is public XML and reliably
contains arts-related news and event announcements.

No API key needed. No external dependencies required.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED for cache busting
  - Deferred imports inside function body
  - Graceful fallback on failure
  - Uses shared http_utils
"""

import time


class UCLAArtsFetch:
    """Fetches arts & culture content from the UCLA Newsroom RSS feed."""

    CATEGORY = "UCLA Daily/Fetchers"
    FUNCTION = "fetch_events"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    _DEFAULT_RSS = "https://newsroom.ucla.edu/cats/arts_+_culture.xml"
    _SOURCE = "UCLA Arts & Entertainment"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
                "rss_url": ("STRING", {
                    "default": "https://newsroom.ucla.edu/cats/arts_+_culture.xml",
                    "tooltip": "UCLA Arts & Culture RSS feed. arts.ucla.edu is JS-rendered, so we use the Newsroom feed."
                }),
                "max_items": ("INT", {
                    "default": 5,
                    "min": 1,
                    "max": 20,
                    "tooltip": "Maximum number of arts items to pull."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    def fetch_events(self, ucla_data, rss_url, max_items):
        from .ucla_http_utils import http_get, parse_rss_items, format_segment

        raw_xml = http_get(rss_url)

        if raw_xml is None:
            ucla_data["errors"].append({
                "source": self._SOURCE,
                "error": "Failed to fetch arts RSS feed",
                "url": rss_url,
            })
            print("[UCLA Daily] Arts fetch failed — no data added.")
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
                "type": "Performance / Arts",
            }
            ucla_data["events"].append(event_obj)
            this_source_events.append(event_obj)

        segment = format_segment(self._SOURCE, this_source_events)
        print(f"[UCLA Daily] Fetched {len(items)} items from UCLA Arts RSS.")
        return (ucla_data, segment)
