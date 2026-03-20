"""
ComfyUI-UCLADaily — Custom node pack for aggregating UCLA campus news and events.

Provides a pipeline of nodes:
  DataInit → Fetchers (Med, Film, Fowler, Arts, Newsroom, CS, Hammer,
  SEIS, Eventbrite) → Narrator (Qwen2.5 rewriter) → Pulse Report
  Plus: Housing Info (static boilerplate for lobby display)

All feeds are public and keyless. No API keys required.
Custom type UCLA_DATA ensures type-safe connections between nodes.

Survival guide rules applied:
  - NODE_CLASS_MAPPINGS keys are permanent public IDs (rule #6)
  - NODE_DISPLAY_NAME_MAPPINGS for clean UI labels
  - __all__ exports both mappings
"""

from .nodes.ucla_data_init import UCLADailyDataInit
from .nodes.ucla_med_fetch import UCLAMedFetch
from .nodes.ucla_film_archive_fetch import UCLAFilmArchiveFetch
from .nodes.ucla_fowler_fetch import UCLAFowlerFetch
from .nodes.ucla_arts_fetch import UCLAArtsFetch
from .nodes.ucla_newsroom_fetch import UCLANewsroomFetch
from .nodes.ucla_cs_fetch import UCLACSFetch
from .nodes.ucla_hammer_fetch import UCLAHammerFetch
from .nodes.ucla_seis_fetch import UCLASEISFetch
from .nodes.ucla_eventbrite_fetch import UCLAEventbriteFetch
from .nodes.ucla_narrator import UCLANarrator
from .nodes.ucla_housing_info import UCLAHousingInfo
from .nodes.ucla_lobby_card import UCLALobbyCard
from .nodes.ucla_deep_dive import UCLADeepDiveCard, UCLADeepDiveBatch
from .nodes.ucla_slideshow import UCLASlideshowExport
from .nodes.ucla_daily_pulse import UCLADailyPulse

NODE_CLASS_MAPPINGS = {
    "UCLADailyDataInit": UCLADailyDataInit,
    "UCLAMedFetch": UCLAMedFetch,
    "UCLAFilmArchiveFetch": UCLAFilmArchiveFetch,
    "UCLAFowlerFetch": UCLAFowlerFetch,
    "UCLAArtsFetch": UCLAArtsFetch,
    "UCLANewsroomFetch": UCLANewsroomFetch,
    "UCLACSFetch": UCLACSFetch,
    "UCLAHammerFetch": UCLAHammerFetch,
    "UCLASEISFetch": UCLASEISFetch,
    "UCLAEventbriteFetch": UCLAEventbriteFetch,
    "UCLANarrator": UCLANarrator,
    "UCLAHousingInfo": UCLAHousingInfo,
    "UCLALobbyCard": UCLALobbyCard,
    "UCLADeepDiveCard": UCLADeepDiveCard,
    "UCLADeepDiveBatch": UCLADeepDiveBatch,
    "UCLASlideshowExport": UCLASlideshowExport,
    "UCLADailyPulse": UCLADailyPulse,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "UCLADailyDataInit": "UCLA Daily: Data Init",
    "UCLAMedFetch": "UCLA Daily: Med Fetch",
    "UCLAFilmArchiveFetch": "UCLA Daily: Film Archive Fetch",
    "UCLAFowlerFetch": "UCLA Daily: Fowler Fetch",
    "UCLAArtsFetch": "UCLA Daily: Arts Fetch",
    "UCLANewsroomFetch": "UCLA Daily: Newsroom Fetch",
    "UCLACSFetch": "UCLA Daily: CS Fetch",
    "UCLAHammerFetch": "UCLA Daily: Hammer Fetch",
    "UCLASEISFetch": "UCLA Daily: SEIS Fetch",
    "UCLAEventbriteFetch": "UCLA Daily: Eventbrite Fetch",
    "UCLANarrator": "UCLA Daily: Narrator (Qwen2.5)",
    "UCLAHousingInfo": "UCLA Daily: Housing Info",
    "UCLALobbyCard": "UCLA Daily: Lobby Card",
    "UCLADeepDiveCard": "UCLA Daily: Deep Dive Card",
    "UCLADeepDiveBatch": "UCLA Daily: Deep Dive Batch",
    "UCLASlideshowExport": "UCLA Daily: Slideshow Export (MP4)",
    "UCLADailyPulse": "UCLA Daily: Pulse Report",
}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
