"""
UCLADailyPulse — The final report compiler for the UCLA Daily pipeline.

Takes the accumulated UCLA_DATA from all fetcher nodes and compiles it
into a human-readable text report and a JSON string.

Groups events by source, includes error summary, and respects the
horizon_days setting from DataInit.

Survival guide rules applied:
  - Only stdlib at module scope
  - IS_CHANGED via NaN (always re-render since upstream data changes)
  - OUTPUT_NODE = True (terminal node in the graph)
"""

import json
import time
from datetime import datetime


class UCLADailyPulse:
    """Compiles all fetched UCLA data into a daily brief report."""

    CATEGORY = "UCLA Daily"
    FUNCTION = "generate_pulse"
    RETURN_TYPES = ("STRING", "STRING",)
    RETURN_NAMES = ("daily_report_text", "report_json",)
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA",),
            },
            "optional": {
                "report_style": (["brief", "detailed", "broadcast"], {
                    "default": "brief",
                    "tooltip": "brief=compact summary, detailed=full descriptions, broadcast=radio-script style."
                }),
                "include_errors": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Include a section listing any fetch errors at the end of the report."
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        """Always re-generate — upstream data is live."""
        return float("NaN")

    def generate_pulse(self, ucla_data, report_style="brief", include_errors=True):
        metadata = ucla_data.get("metadata", {})
        events = ucla_data.get("events", [])
        errors = ucla_data.get("errors", [])
        horizon = metadata.get("horizon_days", 3)

        report_name = metadata.get("report_name", "UCLA Daily Brief")
        created_nice = metadata.get("created_at_nice", datetime.now().strftime("%A, %B %d, %Y at %I:%M %p"))

        # --- Build report text ---
        lines = []

        if report_style == "broadcast":
            lines.append(f"Good day. This is the {report_name}.")
            lines.append(f"Compiled on {created_nice}.")
            lines.append(f"Covering the next {horizon} days of UCLA activity.")
            lines.append("")
        else:
            lines.append(f"{'=' * 60}")
            lines.append(f"  {report_name}")
            lines.append(f"  {created_nice}")
            lines.append(f"  Horizon: Next {horizon} days")
            lines.append(f"{'=' * 60}")
            lines.append("")

        if not events:
            lines.append("No events found across any source.")
        else:
            # Group events by source
            by_source = {}
            for evt in events:
                src = evt.get("source", "Unknown")
                if src not in by_source:
                    by_source[src] = []
                by_source[src].append(evt)

            for source, source_events in by_source.items():
                if report_style == "broadcast":
                    lines.append(f"From {source}:")
                else:
                    lines.append(f"--- {source} ({len(source_events)} items) ---")

                for i, evt in enumerate(source_events):
                    title = evt.get("title", "Untitled")
                    date = evt.get("date", "TBD")
                    desc = evt.get("description", "")
                    url = evt.get("url", "")
                    evt_type = evt.get("type", "")

                    if report_style == "brief":
                        lines.append(f"  [{i+1}] {title}")
                        lines.append(f"      {date} | {evt_type}")
                    elif report_style == "detailed":
                        lines.append(f"  [{i+1}] {title}")
                        lines.append(f"      Date: {date}")
                        lines.append(f"      Type: {evt_type}")
                        if desc:
                            lines.append(f"      {desc}")
                        if url:
                            lines.append(f"      Link: {url}")
                    elif report_style == "broadcast":
                        lines.append(f"  {title}. {desc}" if desc else f"  {title}.")

                lines.append("")

        # Error summary
        if include_errors and errors:
            lines.append(f"--- Fetch Errors ({len(errors)}) ---")
            for err in errors:
                lines.append(f"  [{err.get('source', '?')}] {err.get('error', 'Unknown error')}")
            lines.append("")

        # Stats footer
        lines.append(f"Total events: {len(events)} | Sources: {len(set(e.get('source','') for e in events))} | Errors: {len(errors)}")

        compiled_text = "\n".join(lines)

        # Attach compiled text to the data for downstream use
        ucla_data["compiled_text"] = compiled_text
        ucla_data["stats"] = {
            "total_events": len(events),
            "total_errors": len(errors),
            "sources": list(set(e.get("source", "") for e in events)),
            "generated_at": datetime.now().isoformat(),
        }

        # --- Auto-log ---
        try:
            log_time = time.strftime("%Y-%m-%d %H:%M:%S")
            with open("ucla_daily_pulse_log.txt", "a", encoding="utf-8") as f:
                f.write(f"[{log_time}] ({report_style})\n{compiled_text}\n\n")
        except Exception as e:
            print(f"[UCLA Daily] Could not save text log: {e}")

        print(f"[UCLA Daily] Pulse generated: {len(events)} events, {len(errors)} errors.")
        return (compiled_text, json.dumps(ucla_data, indent=2))
