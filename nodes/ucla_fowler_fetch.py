"""
UCLAFowlerFetch — Fetches events from the Fowler Museum at UCLA.

Scrapes the public events page via regex-based link extraction.
No API key needed. No external dependencies required.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED for cache busting
  - Deferred imports
  - Graceful fallback on failure
  - Uses shared http_utils
"""

import time


class UCLAFowlerFetch:
    """Fetches exhibitions and events from the Fowler Museum at UCLA."""

    CATEGORY = "UCLA Daily/Fetchers"
    FUNCTION = "fetch_events"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    _BASE_URL = "https://fowler.ucla.edu"
    _SOURCE = "Fowler Museum at UCLA"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
                "url": ("STRING", {
                    "default": "https://fowler.ucla.edu/events/",
                    "tooltip": "Fowler Museum events page URL."
                }),
                "max_items": ("INT", {
                    "default": 5,
                    "min": 1,
                    "max": 20,
                    "tooltip": "Maximum number of events to extract."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    def fetch_events(self, ucla_data, url, max_items):
        from .ucla_http_utils import http_get, extract_event_links, format_segment

        html = http_get(url)

        if html is None:
            ucla_data["errors"].append({
                "source": self._SOURCE,
                "error": "Failed to fetch events page",
                "url": url,
            })
            print("[UCLA Daily] Fowler fetch failed — no data added.")
            return (ucla_data, "")

        links = extract_event_links(
            html,
            base_url=self._BASE_URL,
            max_items=max_items,
            path_keywords=["event", "exhibit", "gallery", "program",
                           "performance", "workshop", "lecture", "tour"],
            min_title_len=8,
        )

        this_source_events = []
        for item in links:
            event_obj = {
                "source": self._SOURCE,
                "title": item["title"],
                "date": "Upcoming",
                "url": item["url"],
                "description": "Exhibition or event at the Fowler Museum.",
                "type": "Exhibition / Event",
            }
            ucla_data["events"].append(event_obj)
            this_source_events.append(event_obj)

        segment = format_segment(self._SOURCE, this_source_events)
        print(f"[UCLA Daily] Fetched {len(links)} items from Fowler Museum.")
        return (ucla_data, segment)
