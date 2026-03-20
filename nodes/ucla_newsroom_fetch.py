"""
UCLANewsroomFetch — Fetches from any UCLA Newsroom RSS category feed.

UCLA Newsroom provides 11 public RSS feeds covering the full campus:
  - Main, Science+Tech, Health+Behavior, Environment+Climate,
    Nation/World/Society, Arts+Culture, Students+Campus, University News,
    UCLA in the Community, Faculty+Staff, Opinion+Voices

No API key needed. All feeds are public XML/RSS.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED for cache busting
  - Deferred imports inside function body
  - Graceful fallback on failure
  - Uses shared http_utils
"""

import time


class UCLANewsroomFetch:
    """Fetches news from any UCLA Newsroom RSS category feed."""

    CATEGORY = "UCLA Daily/Fetchers"
    FUNCTION = "fetch_newsroom"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    # All known UCLA Newsroom RSS feeds (discovered March 2026)
    _FEED_MAP = {
        "main_feed": "https://newsroom.ucla.edu/rss.xml",
        "science_technology": "https://newsroom.ucla.edu/cats/science_+_technology.xml",
        "health_behavior": "https://newsroom.ucla.edu/cats/health_+_behavior.xml",
        "environment_climate": "https://newsroom.ucla.edu/cats/environment_+_climate.xml",
        "nation_world_society": "https://newsroom.ucla.edu/cats/nation_world_+_society.xml",
        "arts_culture": "https://newsroom.ucla.edu/cats/arts_+_culture.xml",
        "students_campus": "https://newsroom.ucla.edu/cats/students_+_campus_life.xml",
        "university_news": "https://newsroom.ucla.edu/cats/university_news.xml",
        "ucla_community": "https://newsroom.ucla.edu/cats/ucla_in_the_community.xml",
        "faculty_staff": "https://newsroom.ucla.edu/cats/faculty_+_staff.xml",
        "opinion_voices": "https://newsroom.ucla.edu/cats/opinion_+_voices.xml",
    }

    # Human-readable source labels for the pulse report
    _LABEL_MAP = {
        "main_feed": "UCLA Newsroom (Main)",
        "science_technology": "UCLA Newsroom: Science & Technology",
        "health_behavior": "UCLA Newsroom: Health & Behavior",
        "environment_climate": "UCLA Newsroom: Environment & Climate",
        "nation_world_society": "UCLA Newsroom: Nation, World & Society",
        "arts_culture": "UCLA Newsroom: Arts & Culture",
        "students_campus": "UCLA Newsroom: Students & Campus Life",
        "university_news": "UCLA Newsroom: University News",
        "ucla_community": "UCLA Newsroom: UCLA in the Community",
        "faculty_staff": "UCLA Newsroom: Faculty & Staff",
        "opinion_voices": "UCLA Newsroom: Opinion & Voices",
    }

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
                "category": (list(UCLANewsroomFetch._FEED_MAP.keys()), {
                    "default": "main_feed",
                    "tooltip": "Which UCLA Newsroom RSS category to pull from."
                }),
                "max_items": ("INT", {
                    "default": 5,
                    "min": 1,
                    "max": 20,
                    "tooltip": "Maximum number of news items to pull from the feed."
                }),
            },
            "optional": {
                "custom_rss_url": ("STRING", {
                    "default": "",
                    "tooltip": "Override: paste a custom RSS URL here to use instead of the dropdown."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    def fetch_newsroom(self, ucla_data, category, max_items, custom_rss_url=""):
        from .ucla_http_utils import http_get, parse_rss_items, format_segment

        # Use custom URL if provided, otherwise use the category dropdown
        if custom_rss_url and custom_rss_url.strip():
            rss_url = custom_rss_url.strip()
            source_label = "UCLA Newsroom (Custom)"
        else:
            rss_url = self._FEED_MAP.get(category, self._FEED_MAP["main_feed"])
            source_label = self._LABEL_MAP.get(category, "UCLA Newsroom")

        raw_xml = http_get(rss_url)

        if raw_xml is None:
            ucla_data["errors"].append({
                "source": source_label,
                "error": "Failed to fetch RSS feed",
                "url": rss_url,
            })
            print(f"[UCLA Daily] Newsroom fetch failed for {category}.")
            return (ucla_data, "")

        items = parse_rss_items(raw_xml, max_items=max_items)

        this_source_events = []
        for item in items:
            event_obj = {
                "source": source_label,
                "title": item["title"],
                "date": item["pub_date"],
                "url": item["link"],
                "description": item["description"],
                "type": "News / Article",
            }
            ucla_data["events"].append(event_obj)
            this_source_events.append(event_obj)

        segment = format_segment(source_label, this_source_events)
        print(f"[UCLA Daily] Fetched {len(items)} items from {source_label}.")
        return (ucla_data, segment)
