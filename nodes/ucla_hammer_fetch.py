"""
UCLAHammerFetch — Fetches events from the Hammer Museum at UCLA.

Scrapes the public programs-events page at hammer.ucla.edu.
Server-rendered HTML — real event links are in the page source.
Event detail URLs follow the pattern:
    https://hammer.ucla.edu/programs-events/{year}/{event-slug}

The default URL includes a start_date query param set to today's date
so the scrape always pulls current/upcoming events.

No API key needed. No external dependencies required.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED for cache busting
  - Deferred imports inside function body
  - Graceful fallback on failure
  - Uses shared http_utils
"""

import time


class UCLAHammerFetch:
    """Fetches programs and events from the Hammer Museum at UCLA."""

    CATEGORY = "UCLA Daily/Fetchers"
    FUNCTION = "fetch_events"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    _BASE_URL = "https://hammer.ucla.edu"
    _SOURCE = "Hammer Museum at UCLA"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
                "max_items": ("INT", {
                    "default": 10,
                    "min": 1,
                    "max": 30,
                    "tooltip": "Maximum number of events to extract."
                }),
            },
            "optional": {
                "custom_url": ("STRING", {
                    "default": "",
                    "tooltip": "Override URL. Leave blank to auto-generate with today's date."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    def _build_url(self):
        """Build the events URL with today's date as start_date."""
        from datetime import datetime
        today = datetime.now().strftime("%m%%2F%d%%2F%Y")
        return f"{self._BASE_URL}/programs-events?start_date={today}"

    def _extract_dated_events(self, html, max_items):
        """
        Extract events with dates/times from Hammer's listing HTML.

        The page uses this structure per event:
          <div class="views-row"><article>
            <a href="/programs-events/YYYY/slug">
              <h3>Title</h3>
              <div class="result-item__occurrence">
                Thu Mar 19
                <span class="occurrence__time">12:30 PM</span>
              </div>
            </a>
          </article></div>
        """
        import re

        events = []
        # Split into per-event blocks
        blocks = re.findall(
            r'<div class="views-row">(.*?)</article>',
            html, re.DOTALL
        )

        for block in blocks:
            if len(events) >= max_items:
                break

            # URL from <a href="/programs-events/...">
            href_m = re.search(
                r'href="(/programs-events/[^"]+)"', block
            )
            if not href_m:
                continue
            url = self._BASE_URL + href_m.group(1)

            # Title from <h2> or <h3> heading
            from html import unescape
            from .ucla_http_utils import fix_encoding
            title_m = re.search(r'<h\d[^>]*>(.*?)</h\d>', block, re.DOTALL)
            title = fix_encoding(unescape(re.sub(r'<[^>]+>', '', title_m.group(1)).strip())) if title_m else ""
            if not title or len(title) < 3:
                continue

            # Date: "Thu Mar 19" inside result-item__occurrence
            date_m = re.search(
                r'((?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+'
                r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2})',
                block, re.IGNORECASE
            )
            date_str = date_m.group(1).strip() if date_m else ""

            # Time: <span class="occurrence__time">12:30 PM</span>
            time_m = re.search(
                r'occurrence__time[^>]*>(.*?)<', block, re.DOTALL
            )
            time_str = time_m.group(1).strip() if time_m else ""

            # Compose display date
            if date_str and time_str:
                display_date = f"{date_str}, {time_str}"
            elif date_str:
                display_date = date_str
            else:
                display_date = "Upcoming"

            events.append({
                "title": title,
                "date": display_date,
                "url": url,
            })

        return events

    def fetch_events(self, ucla_data, max_items, custom_url=""):
        from .ucla_http_utils import http_get, format_segment

        url = custom_url.strip() if custom_url and custom_url.strip() else self._build_url()

        html = http_get(url)

        if html is None:
            ucla_data["errors"].append({
                "source": self._SOURCE,
                "error": "Failed to fetch Hammer events page",
                "url": url,
            })
            print("[UCLA Daily] Hammer fetch failed — no data added.")
            return (ucla_data, "")

        # Extract events with date/time data
        dated_events = self._extract_dated_events(html, max_items)

        # If dated extraction found nothing, fall back to generic link extraction
        if not dated_events:
            from .ucla_http_utils import extract_event_links
            links = extract_event_links(
                html, base_url=self._BASE_URL, max_items=max_items,
                path_keywords=["programs-events/"], min_title_len=8,
            )
            dated_events = [{"title": l["title"], "date": "Upcoming", "url": l["url"]} for l in links]

        this_source_events = []
        for item in dated_events:
            event_obj = {
                "source": self._SOURCE,
                "title": item["title"],
                "date": item["date"],
                "url": item["url"],
                "description": "Program or event at the Hammer Museum.",
                "type": "Exhibition / Performance",
                "location": "Hammer Museum",
            }
            ucla_data["events"].append(event_obj)
            this_source_events.append(event_obj)

        segment = format_segment(self._SOURCE, this_source_events)
        print(f"[UCLA Daily] Fetched {len(dated_events)} items from Hammer Museum.")
        return (ucla_data, segment)
