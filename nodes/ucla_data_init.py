"""
UCLADailyDataInit — Central config node for the UCLA Daily pipeline.

Initializes the UCLA_DATA structure that flows through all fetcher nodes
and terminates at UCLADailyPulse.

No API keys needed. All feeds are free and keyless.
Only stdlib imports at module scope.

Survival guide rules applied:
  - IS_CHANGED returns time.time() so every queue run re-fetches (rule #8)
  - Only stdlib at module scope
  - Tooltips on all widgets
  - Custom type UCLA_DATA prevents accidental cross-wiring
"""

import time
from datetime import datetime


class UCLADailyDataInit:
    """Central config: report name, time window, and pipeline seed."""

    CATEGORY = "UCLA Daily"
    FUNCTION = "init_data"
    RETURN_TYPES = ("UCLA_DATA",)
    RETURN_NAMES = ("ucla_data",)
    OUTPUT_NODE = False

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "report_name": ("STRING", {
                    "default": "UCLA_Daily_Brief",
                    "tooltip": "Name for this report run. Appears in the pulse output header."
                }),
                "horizon_days": ("INT", {
                    "default": 3,
                    "min": 1,
                    "max": 30,
                    "tooltip": "How many days ahead to include events (1=today only, 7=this week)."
                }),
                "seed": ("INT", {
                    "default": 0,
                    "min": 0,
                    "max": 0xffffffffffffffff,
                    "tooltip": "0 = use current timestamp. Non-zero = deterministic for testing."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Force re-execution every queue run so fetchers always pull fresh data."""
        return time.time()

    def init_data(self, report_name, horizon_days, seed):
        init_time = datetime.now()

        data = {
            "metadata": {
                "report_name": report_name,
                "created_at": init_time.isoformat(),
                "created_at_nice": init_time.strftime("%A, %B %d, %Y at %I:%M %p"),
                "horizon_days": horizon_days,
                "seed": seed if seed != 0 else int(time.time()) % 2**32,
            },
            "events": [],
            "errors": [],
        }

        print(f"[UCLA Daily] Initialized report: {report_name} (horizon={horizon_days}d)")
        return (data,)
