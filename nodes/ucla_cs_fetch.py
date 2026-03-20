"""
UCLACSFetch — Fetches events from the UCLA Computer Science department.

Scrapes the public events page at cs.ucla.edu/events/.
The CS site is server-rendered HTML — real links are in the page source.
Event detail URLs follow the pattern:
    https://www.cs.ucla.edu/upcoming-events/{event-slug}/

No API key needed. No external dependencies required.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED for cache busting
  - Deferred imports inside function body
  - Graceful fallback on failure
  - Uses shared http_utils
"""

import time


class UCLACSFetch:
    """Fetches seminars and events from UCLA Computer Science."""

    CATEGORY = "UCLA Daily/Fetchers"
    FUNCTION = "fetch_events"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    _BASE_URL = "https://www.cs.ucla.edu"
    _SOURCE = "UCLA Computer Science"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
                "url": ("STRING", {
                    "default": "https://www.cs.ucla.edu/events/",
                    "tooltip": "UCLA CS department events page URL."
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
                "error": "Failed to fetch CS events page",
                "url": url,
            })
            print("[UCLA Daily] CS fetch failed — no data added.")
            return (ucla_data, "")

        # CS event detail links live under /upcoming-events/ and /seminars/
        links = extract_event_links(
            html,
            base_url=self._BASE_URL,
            max_items=max_items,
            path_keywords=["upcoming-events/", "seminars/", "event/",
                           "lecture/", "colloquium/", "workshop/"],
            min_title_len=10,
        )

        this_source_events = []
        for item in links:
            event_obj = {
                "source": self._SOURCE,
                "title": item["title"],
                "date": "Upcoming",
                "url": item["url"],
                "description": "Seminar or event at UCLA CS Department.",
                "type": "Seminar / Lecture",
            }
            ucla_data["events"].append(event_obj)
            this_source_events.append(event_obj)

        segment = format_segment(self._SOURCE, this_source_events)
        print(f"[UCLA Daily] Fetched {len(links)} items from UCLA CS.")
        return (ucla_data, segment)
