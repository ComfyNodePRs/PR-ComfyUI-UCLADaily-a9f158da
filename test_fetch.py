"""
test_fetch.py — End-to-end smoke test for UCLADaily nodes.

Run from the ComfyUI-UCLADaily directory:
    python test_fetch.py

Tests the full pipeline: DataInit → Fetchers → Housing → Narrator (passthrough) → Pulse
without needing ComfyUI running.

All fetchers now return (ucla_data, segment_text) dual outputs.
Narrator tested in passthrough mode (no GPU/Qwen needed).
"""

import sys
import json

# Make nodes importable outside ComfyUI
from nodes.ucla_data_init import UCLADailyDataInit
from nodes.ucla_med_fetch import UCLAMedFetch
from nodes.ucla_film_archive_fetch import UCLAFilmArchiveFetch
from nodes.ucla_fowler_fetch import UCLAFowlerFetch
from nodes.ucla_arts_fetch import UCLAArtsFetch
from nodes.ucla_newsroom_fetch import UCLANewsroomFetch
from nodes.ucla_cs_fetch import UCLACSFetch
from nodes.ucla_hammer_fetch import UCLAHammerFetch
from nodes.ucla_seis_fetch import UCLASEISFetch
from nodes.ucla_eventbrite_fetch import UCLAEventbriteFetch
from nodes.ucla_narrator import UCLANarrator
from nodes.ucla_housing_info import UCLAHousingInfo
from nodes.ucla_lobby_card import UCLALobbyCard
from nodes.ucla_daily_pulse import UCLADailyPulse


def run_test():
    print("=" * 60)
    print("  UCLA Daily — End-to-End Smoke Test")
    print("=" * 60)

    segments = []  # collect per-source segment_text outputs

    # 1. Init
    print("\n[ 1/13] DataInit...")
    init_node = UCLADailyDataInit()
    data = init_node.init_data("Test Report", horizon_days=3, seed=42)[0]
    assert "events" in data
    assert "errors" in data
    assert "metadata" in data
    print(f"  OK — report: {data['metadata']['report_name']}")

    # 2. Med Fetch (RSS)
    print("\n[ 2/13] Med Fetch (RSS)...")
    med_node = UCLAMedFetch()
    data, seg = med_node.fetch_med_news(
        data,
        rss_url="https://newsroom.ucla.edu/cats/health_+_behavior.xml",
        max_items=3
    )
    segments.append(("MED", seg))
    med_count = len([e for e in data["events"] if "Health" in e.get("source", "")])
    print(f"  OK — {med_count} items | segment: {len(seg)} chars")

    # 3. Film Archive (RSS filtered)
    print("\n[ 3/13] Film Archive Fetch (RSS filtered)...")
    film_node = UCLAFilmArchiveFetch()
    data, seg = film_node.fetch_events(
        data,
        rss_url="https://newsroom.ucla.edu/rss.xml",
        max_items=3
    )
    segments.append(("FILM", seg))
    film_count = len([e for e in data["events"] if "Film" in e.get("source", "")])
    print(f"  OK — {film_count} items | segment: {len(seg)} chars")

    # 4. Fowler (HTML scrape)
    print("\n[ 4/13] Fowler Fetch (HTML)...")
    fowler_node = UCLAFowlerFetch()
    data, seg = fowler_node.fetch_events(
        data,
        url="https://fowler.ucla.edu/events/",
        max_items=3
    )
    segments.append(("FOWLER", seg))
    fowler_count = len([e for e in data["events"] if "Fowler" in e.get("source", "")])
    print(f"  OK — {fowler_count} items | segment: {len(seg)} chars")

    # 5. Arts (RSS)
    print("\n[ 5/13] Arts Fetch (RSS)...")
    arts_node = UCLAArtsFetch()
    data, seg = arts_node.fetch_events(
        data,
        rss_url="https://newsroom.ucla.edu/cats/arts_+_culture.xml",
        max_items=3
    )
    segments.append(("ARTS", seg))
    arts_count = len([e for e in data["events"] if "Arts" in e.get("source", "")])
    print(f"  OK — {arts_count} items | segment: {len(seg)} chars")

    # 6. Newsroom (RSS)
    print("\n[ 6/13] Newsroom Fetch (RSS)...")
    newsroom_node = UCLANewsroomFetch()
    data, seg = newsroom_node.fetch_newsroom(
        data,
        category="science_technology",
        max_items=3,
        custom_rss_url=""
    )
    segments.append(("NEWSROOM", seg))
    newsroom_count = len([e for e in data["events"] if "Newsroom" in e.get("source", "")])
    print(f"  OK — {newsroom_count} items | segment: {len(seg)} chars")

    # 7. CS Department (HTML scrape)
    print("\n[ 7/13] CS Fetch (HTML)...")
    cs_node = UCLACSFetch()
    data, seg = cs_node.fetch_events(
        data,
        url="https://www.cs.ucla.edu/events/",
        max_items=5
    )
    segments.append(("CS", seg))
    cs_count = len([e for e in data["events"] if "Computer Science" in e.get("source", "")])
    print(f"  OK — {cs_count} items | segment: {len(seg)} chars")

    # 8. Hammer Museum (HTML scrape)
    print("\n[ 8/13] Hammer Fetch (HTML)...")
    hammer_node = UCLAHammerFetch()
    data, seg = hammer_node.fetch_events(
        data,
        max_items=5,
        custom_url=""
    )
    segments.append(("HAMMER", seg))
    hammer_count = len([e for e in data["events"] if "Hammer" in e.get("source", "")])
    print(f"  OK — {hammer_count} items | segment: {len(seg)} chars")

    # 9. SEIS (HTML scrape)
    print("\n[ 9/13] SEIS Fetch (HTML)...")
    seis_node = UCLASEISFetch()
    data, seg = seis_node.fetch_events(
        data,
        url="https://seis.ucla.edu/events/",
        max_items=5
    )
    segments.append(("SEIS", seg))
    seis_count = len([e for e in data["events"] if "Education" in e.get("source", "")])
    print(f"  OK — {seis_count} items | segment: {len(seg)} chars")

    # 10. Eventbrite (JSON scrape)
    print("\n[10/13] Eventbrite Fetch...")
    eb_node = UCLAEventbriteFetch()
    data, seg = eb_node.fetch_events(
        data,
        max_items=5,
        search_url="https://www.eventbrite.com/d/ca--culver-city/ucla/",
        strict_filter=True
    )
    segments.append(("EVENTBRITE", seg))
    eb_count = len([e for e in data["events"] if "Eventbrite" in e.get("source", "")])
    print(f"  OK — {eb_count} items | segment: {len(seg)} chars")

    # 11. Housing Info (static)
    print("\n[11/13] Housing Info (static)...")
    housing_node = UCLAHousingInfo()
    data, seg = housing_node.get_info(
        data,
        building="wilshire_6401",
        include_transport=True,
        custom_notice=""
    )
    segments.append(("HOUSING", seg))
    print(f"  OK — segment: {len(seg)} chars")

    # 12. Narrator (passthrough — no GPU needed)
    print("\n[12/13] Narrator (passthrough mode)...")
    narrator_node = UCLANarrator()
    # Test with the first non-empty segment
    test_seg = next((s for _, s in segments if s), "No segments available.")
    narrated = narrator_node.narrate(
        test_seg,
        mode="passthrough",
        model_size="Qwen2.5-3B-Instruct",
        unload_after=True
    )[0]
    assert narrated == test_seg, "Passthrough should return input unchanged"
    print(f"  OK — passthrough returned {len(narrated)} chars unchanged")

    # 13. Lobby Card
    print("\n[13/16] Lobby Card...")
    lobby_node = UCLALobbyCard()
    best_seg = max(segments, key=lambda x: len(x[1]))[1]
    card_tensor, save_path = lobby_node.render_card(
        best_seg, card_width=1920, card_height=1080,
        show_unofficial_badge=True, save_to_disk=True
    )
    print(f"  OK — tensor shape: {card_tensor.shape}")

    save2 = ""

    # 14. Deep Dive Card (single)
    print("\n[14/16] Deep Dive Card (single)...")
    from nodes.ucla_deep_dive import UCLADeepDiveCard, UCLADeepDiveBatch
    dd_card = UCLADeepDiveCard()
    dd_tensor, dd_path = dd_card.render_deep_dive(
        data, event_index=0, save_to_disk=True,
        show_qr_code=True, enrich_descriptions=True
    )
    print(f"  OK — tensor shape: {dd_tensor.shape}, saved: {dd_path}")

    # 15. Deep Dive Batch
    print("\n[15/16] Deep Dive Batch...")
    dd_batch = UCLADeepDiveBatch()
    batch_tensor, batch_count, batch_dir = dd_batch.render_batch(
        data, max_cards=5, save_to_disk=True
    )
    print(f"  OK — {batch_count} cards, tensor shape: {batch_tensor.shape}")

    # 16. Pulse Report
    print("\n[16/16] Pulse Report...")
    pulse_node = UCLADailyPulse()
    text, json_out = pulse_node.generate_pulse(data, report_style="detailed", include_errors=True)

    print("\n" + "=" * 60)
    print("  PULSE OUTPUT (detailed)")
    print("=" * 60)
    print(text)

    # Segment summary
    print("\n" + "=" * 60)
    print("  PER-SOURCE SEGMENTS")
    print("=" * 60)
    for label, seg in segments:
        status = f"{len(seg)} chars" if seg else "EMPTY"
        print(f"  {label:12s} — {status}")

    # Summary
    total = len(data["events"])
    errors = len(data["errors"])
    sources = len(set(e.get("source", "?") for e in data["events"]))
    print("\n" + "=" * 60)
    print(f"  TEST COMPLETE: {total} events from {sources} sources, {errors} errors")
    if save_path:
        print(f"  LOBBY CARD (dark):  {save_path}")
    if save2:
        print(f"  LOBBY CARD (light): {save2}")
    print("=" * 60)

    if total == 0 and errors == 0:
        print("  WARNING: No events AND no errors — network may be blocked.")
    elif total > 0:
        print("  PASS")
    else:
        print(f"  PARTIAL: All fetches failed ({errors} errors), but error handling works.")


if __name__ == "__main__":
    run_test()
