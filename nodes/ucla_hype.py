"""
Event context generator for UCLA Daily deep dive cards.

Produces factual, university-level contextual information from event
metadata — NOT marketing fluff. Think NPR sidebar, not ad copy.

Generates:
  - Category classification (film, wellness, art, etc.)
  - 2-3 topic tags
  - A factual context line (institution history, series info, access details)
  - Source attribution
"""

import random
import re

# ---- Category classifier ----
_KEYWORDS_TO_CATEGORY = {
    "film": "film", "movie": "film", "screening": "film", "cinema": "film",
    "archive": "film", "restoration": "film", "documentary": "film",
    "meditation": "wellness", "mindful": "wellness", "yoga": "wellness",
    "health": "wellness", "wellbeing": "wellness", "wellness": "wellness",
    "art": "art", "gallery": "art", "exhibition": "art", "museum": "art",
    "sculpture": "art", "painting": "art", "installation": "art",
    "music": "performance", "concert": "performance", "recital": "performance",
    "performance": "performance", "theater": "performance", "theatre": "performance",
    "dance": "performance", "opera": "performance",
    "lecture": "academic", "seminar": "academic", "talk": "academic",
    "symposium": "academic", "conference": "academic", "colloquium": "academic",
    "workshop": "academic", "research": "academic", "science": "academic",
    "technology": "academic", "engineering": "academic", "cs 201": "academic",
    "community": "community", "family": "community", "tour": "community",
    "orientation": "community", "reception": "community", "social": "community",
    "medicine": "medicine", "clinical": "medicine", "therapy": "medicine",
    "cancer": "medicine", "immunotherapy": "medicine", "neurosurg": "medicine",
}

# ---- Tags by category ----
_CATEGORY_TAGS = {
    "film": ["Film", "Cinema", "Screening"],
    "wellness": ["Wellness", "Mindfulness", "Open to All"],
    "art": ["Visual Arts", "Exhibition", "Culture"],
    "performance": ["Performing Arts", "Live Event", "Music"],
    "academic": ["Research", "Lecture", "Knowledge"],
    "community": ["Community", "Campus Life", "Open Event"],
    "medicine": ["Health Sciences", "Research", "UCLA Health"],
    "general": ["UCLA Event", "Campus"],
}

# ---- Factual context templates (keyed by source + category) ----
# These are informational, not promotional. Each is a real fact about
# the institution or series, phrased for a university audience.

_CONTEXT_LINES = {
    # Source-specific
    "Hammer Museum": [
        "The Hammer Museum is a free-admission contemporary art museum operated by UCLA since 1990.",
        "Founded by Armand Hammer. Located at Wilshire & Westwood. All exhibitions and most programs are free.",
        "The Hammer's programs span contemporary art, film, lectures, and community events — all free to the public.",
        "Part of UCLA's public arts mission. The Hammer hosts 300+ programs annually with free admission.",
    ],
    "Fowler Museum": [
        "The Fowler Museum explores global arts and cultures, with free admission. Founded 1963 on UCLA's campus.",
        "One of the few U.S. museums dedicated to non-Western art. Free admission, located on UCLA's north campus.",
        "The Fowler's collection spans 120,000+ ethnographic and archaeological objects from around the world.",
    ],
    "UCLA Film": [
        "The UCLA Film & Television Archive is the world's largest university-held moving image collection.",
        "UCLA's archive holds 450,000+ film and television titles. Second largest in the U.S. after the Library of Congress.",
        "Screenings are typically free and feature rare restorations, independent cinema, and international retrospectives.",
    ],
    "Eventbrite": [
        "Community-organized event listed through Eventbrite. Verify details and registration on the event page.",
        "Third-party listing via Eventbrite. Check the event page for the latest schedule and ticket information.",
    ],
    "UCLA CS": [
        "The CS 201 seminar series brings leading researchers to UCLA's Computer Science department weekly.",
        "UCLA CS ranks among the top 10 U.S. computer science programs (U.S. News). Open seminars are a department tradition.",
    ],
    "UCLA SEIS": [
        "UCLA's School of Education & Information Studies is ranked #2 nationally among public university education schools.",
        "SEIS programs span K-12 policy, higher education, information science, and social research methodology.",
    ],
    "UCLA Health": [
        "UCLA Health is ranked the #1 hospital in California and among the top 5 nationally (U.S. News & World Report).",
        "UCLA's medical research enterprise spans 2,000+ active research projects across the David Geffen School of Medicine.",
    ],
    "UCLA Newsroom": [
        "Published by UCLA's central newsroom. UCLA is the most applied-to university in the United States.",
        "UCLA research news — the university produces $1.7B+ in annual research expenditures across all disciplines.",
    ],
    "UCLA Arts": [
        "UCLA's School of the Arts and Architecture spans art, design, architecture, film/TV, music, theater, and dance.",
        "The Herb Alpert School of Music, the School of TFT, and the Department of Art are all part of UCLA's arts ecosystem.",
    ],

    # Category fallbacks
    "film": [
        "Film screening event. UCLA has been central to American film preservation and education since the 1940s.",
    ],
    "wellness": [
        "Wellness programming is part of UCLA's campus-wide student and community health initiative.",
        "Open to all participants. No registration required unless noted. Part of UCLA's public wellness programs.",
    ],
    "art": [
        "UCLA operates multiple free-admission museums and galleries as part of its public arts mission.",
    ],
    "performance": [
        "UCLA's performing arts venues include Royce Hall, Schoenberg Hall, and the Nimoy Theater.",
    ],
    "academic": [
        "Academic event at UCLA, a public R1 research university and member of the Association of American Universities.",
        "UCLA enrolls 47,000+ students and employs 4,500+ faculty across 130+ departments.",
    ],
    "community": [
        "Campus community event. UCLA's Westwood campus spans 419 acres in west Los Angeles.",
    ],
    "medicine": [
        "UCLA Health operates four hospitals and 270+ clinics, serving 3M+ patient visits annually.",
    ],
    "general": [
        "UCLA is a public research university founded in 1919. Enrollment: 47,000+. Located in Westwood, Los Angeles.",
        "Event at UCLA — the most applied-to university in the U.S., with 180,000+ applications annually.",
    ],
}


def generate_context(event, seed=None):
    """
    Generate factual context for a single event dict.

    Returns a dict with:
      - tags: list[str] (2-3 topic tags)
      - context_line: str (factual one-liner about the institution/series)
      - category: str (broad category)
      - access_note: str (free admission, registration required, etc.)

    Args:
        event: dict with keys title, description, type, source, location, date
        seed: optional int for reproducible output
    """
    rng = random.Random(seed) if seed is not None else random.Random()

    text = " ".join([
        event.get("title", ""),
        event.get("description", ""),
        event.get("type", ""),
        event.get("source", ""),
    ]).lower()

    # ---- Classify category ----
    category_votes = {}
    for keyword, cat in _KEYWORDS_TO_CATEGORY.items():
        if keyword in text:
            category_votes[cat] = category_votes.get(cat, 0) + 1

    if category_votes:
        category = max(category_votes, key=category_votes.get)
    else:
        category = "general"

    # ---- Tags ----
    tags = list(_CATEGORY_TAGS.get(category, _CATEGORY_TAGS["general"]))

    # Add "Free Admission" tag if relevant
    if "free" in text or "no cost" in text:
        if "Free Admission" not in tags and "Open to All" not in tags:
            tags.append("Free Admission")

    tags = tags[:3]

    # ---- Context line — try source-specific first, then category fallback ----
    source = event.get("source", "")
    context_line = ""

    # Try matching source name against context database
    for source_key, lines in _CONTEXT_LINES.items():
        if source_key.lower() in source.lower() or source_key.lower() in text:
            context_line = rng.choice(lines)
            break

    # Fallback to category
    if not context_line:
        cat_lines = _CONTEXT_LINES.get(category, _CONTEXT_LINES["general"])
        context_line = rng.choice(cat_lines)

    # ---- Access note ----
    access_note = ""
    if "free" in text:
        access_note = "Free and open to the public."
    elif "ticket" in text or "registration" in text or "register" in text:
        access_note = "Registration or tickets may be required."
    elif "rsvp" in text:
        access_note = "RSVP requested."

    return {
        "tags": tags,
        "context_line": context_line,
        "category": category,
        "access_note": access_note,
    }
