"""
UCLA venue address & detail lookup.

Maps known venue names/keywords to full street addresses, building info,
and access notes. Used by the deep dive card to display real location data.
"""

# Canonical venue database — address, short note, and lat/lon for future map use
VENUES = {
    "hammer museum": {
        "name": "Hammer Museum",
        "address": "10899 Wilshire Blvd, Los Angeles, CA 90024",
        "building": "Hammer Museum at UCLA",
        "access": "Free admission. Street parking & Lot 36.",
        "area": "Westwood",
    },
    "fowler museum": {
        "name": "Fowler Museum at UCLA",
        "address": "308 Charles E. Young Dr. N, Los Angeles, CA 90024",
        "building": "Fowler Building, north campus",
        "access": "Free admission. Lot 4 nearby.",
        "area": "UCLA Campus — North",
    },
    "ucla film archive": {
        "name": "UCLA Film & Television Archive",
        "address": "1015 N Cahuenga Blvd, Hollywood, CA 90038",
        "building": "Billy Wilder Theater (Hammer) / James Bridges Theater (Melnitz Hall)",
        "access": "Screenings often free. Check archive.org for tickets.",
        "area": "Westwood / Hollywood",
    },
    "billy wilder theater": {
        "name": "Billy Wilder Theater",
        "address": "10899 Wilshire Blvd, Los Angeles, CA 90024",
        "building": "Inside the Hammer Museum",
        "access": "Free admission with Hammer entry.",
        "area": "Westwood",
    },
    "james bridges theater": {
        "name": "James Bridges Theater",
        "address": "235 Charles E. Young Dr. E, Los Angeles, CA 90024",
        "building": "Melnitz Hall, UCLA School of TFT",
        "access": "On campus. Lot 3 nearby.",
        "area": "UCLA Campus — South",
    },
    "melnitz hall": {
        "name": "Melnitz Hall",
        "address": "235 Charles E. Young Dr. E, Los Angeles, CA 90024",
        "building": "School of Theater, Film & Television",
        "access": "On campus. Lot 3 nearby.",
        "area": "UCLA Campus — South",
    },
    "royce hall": {
        "name": "Royce Hall",
        "address": "10745 Dickson Ct, Los Angeles, CA 90024",
        "building": "UCLA's landmark performing arts venue",
        "access": "On campus. Lot 2 & 3 nearby.",
        "area": "UCLA Campus — Central",
    },
    "schoenberg hall": {
        "name": "Schoenberg Music Building",
        "address": "445 Charles E. Young Dr. E, Los Angeles, CA 90024",
        "building": "UCLA Herb Alpert School of Music",
        "access": "On campus.",
        "area": "UCLA Campus — South",
    },
    "broad art center": {
        "name": "Broad Art Center",
        "address": "240 Charles E. Young Dr. N, Los Angeles, CA 90024",
        "building": "UCLA School of the Arts and Architecture",
        "access": "On campus. Free gallery hours.",
        "area": "UCLA Campus — North",
    },
    "ucla luskin": {
        "name": "UCLA Meyer and Renee Luskin Conference Center",
        "address": "425 Westwood Plaza, Los Angeles, CA 90095",
        "building": "Luskin Conference Center & Hotel",
        "access": "On campus. Valet & Lot 8 available.",
        "area": "UCLA Campus — Central",
    },
    "luskin conference": {
        "name": "UCLA Luskin Conference Center",
        "address": "425 Westwood Plaza, Los Angeles, CA 90095",
        "building": "Luskin Conference Center & Hotel",
        "access": "On campus. Valet & Lot 8 available.",
        "area": "UCLA Campus — Central",
    },
    "ucla architecture": {
        "name": "UCLA Architecture & Urban Design",
        "address": "1317 Perloff Hall, Los Angeles, CA 90095",
        "building": "Perloff Hall",
        "access": "On campus. Lot 2 nearby.",
        "area": "UCLA Campus — Central",
    },
    "perloff hall": {
        "name": "Perloff Hall",
        "address": "1317 Perloff Hall, Los Angeles, CA 90095",
        "building": "UCLA AUD — Architecture & Urban Design",
        "access": "On campus.",
        "area": "UCLA Campus — Central",
    },
    "moore hall": {
        "name": "Moore Hall",
        "address": "457 Portola Plaza, Los Angeles, CA 90095",
        "building": "UCLA School of Education & Information Studies",
        "access": "On campus.",
        "area": "UCLA Campus — Central",
    },
    "ucla seis": {
        "name": "UCLA School of Education & Information Studies",
        "address": "457 Portola Plaza (Moore Hall), Los Angeles, CA 90095",
        "building": "Moore Hall",
        "access": "On campus.",
        "area": "UCLA Campus — Central",
    },
    "ucla cs": {
        "name": "UCLA Computer Science Department",
        "address": "404 Westwood Plaza (Eng VI), Los Angeles, CA 90095",
        "building": "Engineering VI",
        "access": "On campus. Lot 8 nearby.",
        "area": "UCLA Campus — South",
    },
    "engineering vi": {
        "name": "Engineering VI",
        "address": "404 Westwood Plaza, Los Angeles, CA 90095",
        "building": "UCLA Samueli School of Engineering",
        "access": "On campus.",
        "area": "UCLA Campus — South",
    },
    "ucla health": {
        "name": "UCLA Health / Ronald Reagan Medical Center",
        "address": "757 Westwood Plaza, Los Angeles, CA 90095",
        "building": "Ronald Reagan UCLA Medical Center",
        "access": "Visitor parking available. Medical Plaza lots.",
        "area": "UCLA Campus — South",
    },
    "wilshire apartments": {
        "name": "UCLA Wilshire Apartments",
        "address": "6401 Wilshire Blvd, Los Angeles, CA 90048",
        "building": "UCLA Housing — Miracle Mile",
        "access": "Resident access. Near Metro Purple Line.",
        "area": "Miracle Mile",
    },
    "6401 wilshire": {
        "name": "UCLA Wilshire Apartments",
        "address": "6401 Wilshire Blvd, Los Angeles, CA 90048",
        "building": "UCLA Housing — Miracle Mile",
        "access": "Resident access. Near Metro Purple Line.",
        "area": "Miracle Mile",
    },
    "ucla tft": {
        "name": "UCLA School of Theater, Film & Television",
        "address": "235 Charles E. Young Dr. E, Los Angeles, CA 90024",
        "building": "Melnitz Hall / Macgowan Hall",
        "access": "On campus.",
        "area": "UCLA Campus — South",
    },
    "griffin club": {
        "name": "Griffin Club Los Angeles",
        "address": "3000 Club Dr, Los Angeles, CA 90064",
        "building": "Private club — Cheviot Hills",
        "access": "Members & guests. Valet parking.",
        "area": "Cheviot Hills",
    },
}


def lookup_venue(location_str, source_str=""):
    """
    Look up a venue by matching location and source text against known venues.

    Returns a dict with keys: name, address, building, access, area.
    Returns None if no match found.
    """
    if not location_str and not source_str:
        return None

    search = (location_str + " " + source_str).lower().strip()

    # Try exact substring matches first (longest key first for specificity)
    sorted_keys = sorted(VENUES.keys(), key=len, reverse=True)
    for key in sorted_keys:
        if key in search:
            return VENUES[key]

    return None
