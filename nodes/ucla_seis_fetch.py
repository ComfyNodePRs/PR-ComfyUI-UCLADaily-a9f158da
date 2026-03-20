"""
UCLASEISFetch — Fetches events from UCLA School of Education & Information Studies.

Scrapes the public events page at seis.ucla.edu/events/.
Server-rendered HTML with structured event links.
Event detail URLs follow the pattern:
    https://seis.ucla.edu/event/{event-slug}/

No API key needed. No external dependencies required.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED for cache busting
  - Deferred imports inside function body
  - Graceful fallback on failure
  - Uses shared http_utils
"""

import time


class UCLASEISFetch:
    """Fetches events from UCLA School of Education & Information Studies."""

    CATEGORY = "UCLA Daily/Fetchers"
    FUNCTION = "fetch_events"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    _BASE_URL = "https://seis.ucla.edu"
    _SOURCE = "UCLA Education & Information Studies"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
                "url": ("STRING", {
                    "default": "https://seis.ucla.edu/events/",
                    "tooltip": "UCLA SEIS events page URL."
                }),
                "max_items": ("INT", {
                    "default": 10,
                    "min": 1,
                    "max": 30,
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
                "error": "Failed to fetch SEIS events page",
                "url": url,
            })
            print("[UCLA Daily] SEIS fetch failed — no data added.")
            return (ucla_data, "")

        # SEIS event detail links live under /event/{slug}/
        links = extract_event_links(
            html,
            base_url=self._BASE_URL,
            max_items=max_items,
            path_keywords=["event/", "events/"],
            min_title_len=10,
        )

        this_source_events = []
        for item in links:
            event_obj = {
                "source": self._SOURCE,
                "title": item["title"],
                "date": "Upcoming",
                "url": item["url"],
                "description": "Event at UCLA School of Education & Information Studies.",
                "type": "Lecture / Seminar",
            }
            ucla_data["events"].append(event_obj)
            this_source_events.append(event_obj)

        segment = format_segment(self._SOURCE, this_source_events)
        print(f"[UCLA Daily] Fetched {len(links)} items from UCLA SEIS.")
        return (ucla_data, segment)
