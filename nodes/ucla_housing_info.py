"""
UCLAHousingInfo — Static boilerplate card for UCLA Housing lobby displays.

Outputs useful housing info: emergency contacts, housing office phone,
building address, maintenance request info. This is NOT a live fetcher —
it's a static reference card that can be displayed on lobby TVs alongside
the dynamic event feeds.

Intended use: pipe the segment_text into a display compositor or narrator
so lobby screens always show essential building info alongside events.

No API key needed. No network access. Pure static output.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED returns constant (static data, no need to re-run)
  - No deferred imports needed (no heavy deps)
  - Graceful structure matching other UCLA Daily nodes
"""


class UCLAHousingInfo:
    """Static boilerplate info card for UCLA Housing lobby display."""

    CATEGORY = "UCLA Daily"
    FUNCTION = "get_info"
    RETURN_TYPES = ("UCLA_DATA", "STRING",)
    RETURN_NAMES = ("ucla_data", "segment_text",)
    OUTPUT_NODE = False

    # -- Static housing data (unofficial, public info) --------------------------
    # Sources: housing.ucla.edu, public signage at 6401 Wilshire

    _BUILDINGS = {
        "wilshire_6401": {
            "name": "Wilshire Apartments — 6401 Wilshire Blvd",
            "address": "6401 Wilshire Blvd, Los Angeles, CA 90048",
            "neighborhood": "Miracle Mile / Mid-Wilshire",
            "units": "Studio, 1BR, Studio + Den",
        },
    }

    _CONTACTS = {
        "housing_office": {
            "label": "UCLA Housing Service Center",
            "phone": "(310) 825-4271",
            "hours": "Mon–Fri 8:00 AM – 5:00 PM",
            "url": "https://housing.ucla.edu",
        },
        "maintenance": {
            "label": "Maintenance / Work Orders",
            "phone": "(310) 825-4321",
            "note": "Submit online via the UCLA Housing portal or call during business hours.",
        },
        "emergency_after_hours": {
            "label": "After-Hours Emergency",
            "phone": "(310) 825-4321",
            "note": "For urgent maintenance emergencies (flooding, no heat, lockout) outside business hours.",
        },
        "ucpd": {
            "label": "UCLA Police Department (UCPD)",
            "phone": "(310) 825-1491",
            "emergency": "911",
            "non_emergency": "(310) 825-1491",
        },
        "transportation": {
            "label": "UCLA BruinBus / Transportation",
            "phone": "(310) 825-2548",
            "url": "https://transportation.ucla.edu",
            "note": "BruinBus routes connect Wilshire apartments to campus.",
        },
    }

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
            },
            "optional": {
                "building": (list(UCLAHousingInfo._BUILDINGS.keys()), {
                    "default": "wilshire_6401",
                    "tooltip": "Which UCLA Housing building to display info for.",
                }),
                "include_transport": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Include BruinBus / transportation info.",
                }),
                "custom_notice": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "tooltip": "Optional custom notice to append (e.g., laundry outage, building meeting).",
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        # Static data — only re-run if custom_notice changes
        notice = kwargs.get("custom_notice", "")
        return hash(notice)

    def get_info(self, ucla_data, building="wilshire_6401",
                 include_transport=True, custom_notice=""):

        bldg = self._BUILDINGS.get(building, self._BUILDINGS["wilshire_6401"])
        lines = []

        # Building header
        lines.append(f"UCLA HOUSING — {bldg['name']}")
        lines.append(f"  {bldg['address']}")
        lines.append("")

        # Contacts
        lines.append("IMPORTANT CONTACTS:")
        for key, info in self._CONTACTS.items():
            if key == "transportation" and not include_transport:
                continue

            lines.append(f"  {info['label']}")
            if "phone" in info:
                lines.append(f"    Phone: {info['phone']}")
            if "emergency" in info:
                lines.append(f"    Emergency: {info['emergency']}")
            if "hours" in info:
                lines.append(f"    Hours: {info['hours']}")
            if "url" in info:
                lines.append(f"    Web: {info['url']}")
            if "note" in info:
                lines.append(f"    Note: {info['note']}")
            lines.append("")

        # Custom notice
        if custom_notice and custom_notice.strip():
            lines.append("NOTICE:")
            lines.append(f"  {custom_notice.strip()}")
            lines.append("")

        segment = "\n".join(lines).strip()

        # Also add to UCLA_DATA as a special "housing" entry
        housing_event = {
            "source": "UCLA Housing",
            "title": f"Housing Info: {bldg['name']}",
            "date": "Static",
            "url": "https://housing.ucla.edu",
            "description": "Building contacts and emergency information.",
            "type": "Info / Reference",
        }
        ucla_data["events"].append(housing_event)

        print(f"[UCLA Daily] Housing info loaded for {bldg['name']}.")
        return (ucla_data, segment)
