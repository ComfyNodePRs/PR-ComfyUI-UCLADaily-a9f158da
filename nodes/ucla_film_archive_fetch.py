"""
UCLAFilmArchiveFetch — Fetches Film & Television Archive content.

The cinema.ucla.edu events page is a Nuxt.js/GraphQL app — fully JS-rendered,
impossible to scrape with stdlib regex. Instead, this node uses a two-pronged
approach:
  1. Primary: UCLA Newsroom main RSS feed, filtered for film/archive keywords
  2. Fallback: If no film-related items found, logs a note (the Newsroom RSS
     covers all UCLA news, so film stories appear when they're published)

No API key needed. No external dependencies required.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED for cache busting
  - Deferred imports inside function body
  - Graceful fallback on failure
  - Uses shared http_utils
"""

import time


class UCLAFilmArchiveFetch:
    """Fetches UCLA Film & Television Archive content from Newsroom RSS."""

    CATEGORY = "UCLA Daily/Fetchers"
    FUNCTION = "fetch_events"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    # Keywords to filter newsroom items for film/archive relevance
    _FILM_KEYWORDS = [
        "film", "archive", "screening", "cinema", "movie",
        "television", "billy wilder", "preservation", "restoration",
        "festival of preservation", "documentary",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
                "rss_url": ("STRING", {
                    "default": "https://newsroom.ucla.edu/rss.xml",
                    "tooltip": "UCLA Newsroom main RSS feed. Items are filtered for film/archive keywords."
                }),
                "max_items": ("INT", {
                    "default": 5,
                    "min": 1,
                    "max": 20,
                    "tooltip": "Maximum number of film-related items to include."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    _SOURCE = "UCLA Film & Television Archive"

    def fetch_events(self, ucla_data, rss_url, max_items):
        from .ucla_http_utils import http_get, parse_rss_items, format_segment

        raw_xml = http_get(rss_url)

        if raw_xml is None:
            ucla_data["errors"].append({
                "source": self._SOURCE,
                "error": "Failed to fetch newsroom RSS feed",
                "url": rss_url,
            })
            print("[UCLA Daily] Film Archive fetch failed — no data added.")
            return (ucla_data, "")

        # Pull more items than needed, then filter for film relevance
        all_items = parse_rss_items(raw_xml, max_items=50)

        matched = []
        for item in all_items:
            text_blob = (
                item["title"].lower() + " " +
                item["description"].lower()
            )
            if any(kw in text_blob for kw in self._FILM_KEYWORDS):
                matched.append(item)
                if len(matched) >= max_items:
                    break

        this_source_events = []
        for item in matched:
            event_obj = {
                "source": self._SOURCE,
                "title": item["title"],
                "date": item["pub_date"],
                "url": item["link"],
                "description": item["description"],
                "type": "Screening / Film News",
            }
            ucla_data["events"].append(event_obj)
            this_source_events.append(event_obj)

        segment = format_segment(self._SOURCE, this_source_events)
        print(f"[UCLA Daily] Fetched {len(matched)} film-related items from Newsroom RSS.")
        return (ucla_data, segment)
