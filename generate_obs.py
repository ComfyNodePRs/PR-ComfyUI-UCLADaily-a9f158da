"""
generate_obs.py — One-shot script to render all UCLA Daily cards and
stitch them into a single MP4 video for OBS/YouTube playback.

Run:  python generate_obs.py

Output:  UCLADaily_OBS.mp4  (in the parent ComfyUI folder)
  - 12 seconds per card
  - 0.5s crossfade between cards
  - 1920x1080 H.264, ready for OBS → YouTube

OBS: add a Media Source pointing at the MP4, set to loop.
"""

import os
import sys
import subprocess
import tempfile
import numpy as np
from PIL import Image

# ---- Config ----
_OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "UCLADAILYOUTPUT")
os.makedirs(_OUT_DIR, exist_ok=True)
OUT_MP4 = os.path.join(_OUT_DIR, "UCLADaily_OBS.mp4")
HORIZON_DAYS = 3
MAX_PER_SOURCE = 5
HOLD_SECONDS = 12
FADE_SECONDS = 0.5
FPS = 30


def save_tensor_to_png(tensor, path):
    """Convert a ComfyUI image tensor to a PNG file."""
    if hasattr(tensor, 'numpy'):
        arr = tensor.squeeze(0).numpy()
    else:
        arr = np.array(tensor)
        if arr.ndim == 4:
            arr = arr.squeeze(0)
    img = Image.fromarray((arr * 255).astype(np.uint8))
    img.save(path, "PNG")


def stitch_mp4(png_paths, output_path, hold_sec=12, fade_sec=0.5, fps=30):
    """
    Stitch a list of PNG files into an MP4 with crossfade transitions.
    Uses ffmpeg concat demuxer with fade filters.
    """
    if not png_paths:
        print("  No cards to stitch!")
        return False

    tmpdir = tempfile.mkdtemp(prefix="ucladaily_")

    # Strategy: create per-card videos, then concat with crossfade.
    # For simplicity and reliability: use ffmpeg's image-to-video per card,
    # then xfade filter chain to join them.

    # Step 1: Create a short video clip for each card (hold_sec duration)
    clip_paths = []
    for i, png in enumerate(png_paths):
        clip = os.path.join(tmpdir, f"clip_{i:04d}.mp4")
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-i", png,
            "-c:v", "libx264", "-t", str(hold_sec),
            "-pix_fmt", "yuv420p", "-r", str(fps),
            "-vf", "scale=1920:1080",
            clip
        ]
        subprocess.run(cmd, capture_output=True, timeout=30)
        clip_paths.append(clip)

    if len(clip_paths) == 1:
        # Single card, just copy
        import shutil
        shutil.copy2(clip_paths[0], output_path)
    else:
        # Step 2: Build xfade filter chain
        # For N clips: N-1 xfade filters chained together
        # Each xfade eats fade_sec from the end of clip A and start of clip B
        # offset = (hold_sec - fade_sec) * (i) where i is the transition index

        inputs = []
        for cp in clip_paths:
            inputs.extend(["-i", cp])

        n = len(clip_paths)

        # Build the complex filter
        filter_parts = []
        # First xfade
        offset = hold_sec - fade_sec
        if n == 2:
            filter_parts.append(
                f"[0:v][1:v]xfade=transition=fade:duration={fade_sec}:offset={offset}[outv]"
            )
        else:
            filter_parts.append(
                f"[0:v][1:v]xfade=transition=fade:duration={fade_sec}:offset={offset}[v1]"
            )
            for i in range(2, n):
                prev_tag = f"v{i-1}"
                # offset accumulates: each new clip adds (hold_sec - fade_sec)
                offset = (hold_sec - fade_sec) * i
                if i == n - 1:
                    filter_parts.append(
                        f"[{prev_tag}][{i}:v]xfade=transition=fade:duration={fade_sec}:offset={offset}[outv]"
                    )
                else:
                    filter_parts.append(
                        f"[{prev_tag}][{i}:v]xfade=transition=fade:duration={fade_sec}:offset={offset}[v{i}]"
                    )

        filter_str = ";".join(filter_parts)

        cmd = ["ffmpeg", "-y"] + inputs + [
            "-filter_complex", filter_str,
            "-map", "[outv]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", str(fps),
            output_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if result.returncode != 0:
            print(f"  ffmpeg xfade failed (too many clips for filter chain), falling back to concat...")
            # Fallback: simple concat without crossfade
            concat_file = os.path.join(tmpdir, "concat.txt")
            with open(concat_file, "w") as f:
                for cp in clip_paths:
                    f.write(f"file '{cp}'\n")
            cmd2 = [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0",
                "-i", concat_file,
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-pix_fmt", "yuv420p", "-r", str(fps),
                output_path
            ]
            subprocess.run(cmd2, capture_output=True, timeout=600)

    # Cleanup temp clips
    for cp in clip_paths:
        try:
            os.remove(cp)
        except OSError:
            pass
    try:
        os.rmdir(tmpdir)
    except OSError:
        pass

    return os.path.exists(output_path)


def main():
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
    from nodes.ucla_housing_info import UCLAHousingInfo
    from nodes.ucla_lobby_card import UCLALobbyCard
    from nodes.ucla_deep_dive import UCLADeepDiveCard

    # Temp dir for card PNGs (these are intermediate, not the final output)
    tmpdir = tempfile.mkdtemp(prefix="ucladaily_cards_")

    print("=" * 60)
    print("  UCLA Daily — MP4 Generator")
    print("=" * 60)

    # ---- Fetch all sources ----
    init = UCLADailyDataInit()
    data = init.init_data("UCLA Daily", horizon_days=HORIZON_DAYS, seed=42)[0]

    n = MAX_PER_SOURCE
    fetches = [
        ("Med",        lambda: UCLAMedFetch().fetch_med_news(data, rss_url="https://newsroom.ucla.edu/cats/health_+_behavior.xml", max_items=n)),
        ("Film",       lambda: UCLAFilmArchiveFetch().fetch_events(data, rss_url="https://newsroom.ucla.edu/rss.xml", max_items=n)),
        ("Fowler",     lambda: UCLAFowlerFetch().fetch_events(data, url="https://fowler.ucla.edu/events/", max_items=n)),
        ("Arts",       lambda: UCLAArtsFetch().fetch_events(data, rss_url="https://newsroom.ucla.edu/cats/arts_+_culture.xml", max_items=n)),
        ("Newsroom",   lambda: UCLANewsroomFetch().fetch_newsroom(data, category="Science & Technology", max_items=n)),
        ("CS",         lambda: UCLACSFetch().fetch_events(data, url="https://www.cs.ucla.edu/events/", max_items=n)),
        ("Hammer",     lambda: UCLAHammerFetch().fetch_events(data, max_items=n)),
        ("SEIS",       lambda: UCLASEISFetch().fetch_events(data, url="https://seis.ucla.edu/events/", max_items=n)),
        ("Eventbrite", lambda: UCLAEventbriteFetch().fetch_events(data, max_items=n)),
        ("Housing",    lambda: UCLAHousingInfo().get_info(data)),
    ]

    for name, fetch_fn in fetches:
        try:
            result = fetch_fn()
            print(f"  OK  {name}")
        except Exception as e:
            print(f"  ERR {name}: {e}")

    total_events = len(data["events"])
    sources = list(set(e.get("source", "?") for e in data["events"]))
    print(f"\n  {total_events} events from {len(sources)} sources\n")

    # ---- Render lobby summary cards ----
    print("Rendering lobby cards...")
    lobby = UCLALobbyCard()
    sources_map = {}
    for e in data["events"]:
        src = e.get("source", "UCLA")
        sources_map.setdefault(src, []).append(e)

    all_pngs = []  # ordered list of PNG paths for the video
    card_idx = 0
    for src_name, src_events in sources_map.items():
        seg_lines = [f"[{src_name}]"]
        for i, e in enumerate(src_events[:4]):
            loc = e.get("location", "")
            loc_str = f" @{loc}" if loc else ""
            seg_lines.append(
                f"  {i+1}. {e['title']} ({e.get('date','Upcoming')}) "
                f"[{e.get('type','')}]{loc_str}"
            )
        seg_text = "\n".join(seg_lines)
        tensor, _ = lobby.render_card(seg_text, show_unofficial_badge=True, save_to_disk=False)
        path = os.path.join(tmpdir, f"{card_idx:04d}_lobby.png")
        save_tensor_to_png(tensor, path)
        all_pngs.append(path)
        card_idx += 1

    lobby_count = card_idx
    print(f"  {lobby_count} lobby cards")

    # ---- Render deep dive cards ----
    print("Rendering deep dive cards...")
    dd = UCLADeepDiveCard()
    for i in range(total_events):
        tensor, _ = dd.render_deep_dive(
            data, event_index=i,
            enrich_descriptions=True,
            save_to_disk=False
        )
        path = os.path.join(tmpdir, f"{card_idx:04d}_deep.png")
        save_tensor_to_png(tensor, path)
        all_pngs.append(path)
        card_idx += 1

    deep_count = card_idx - lobby_count
    total_cards = len(all_pngs)
    print(f"  {deep_count} deep dive cards")
    print(f"\n  Total: {total_cards} cards")

    # ---- Stitch into MP4 ----
    duration_est = total_cards * HOLD_SECONDS - (total_cards - 1) * FADE_SECONDS
    print(f"\nStitching MP4 ({HOLD_SECONDS}s/card, {FADE_SECONDS}s fade)...")
    print(f"  Estimated duration: {int(duration_est // 60)}m {int(duration_est % 60)}s")

    success = stitch_mp4(all_pngs, OUT_MP4,
                         hold_sec=HOLD_SECONDS,
                         fade_sec=FADE_SECONDS,
                         fps=FPS)

    # Cleanup temp PNGs
    for p in all_pngs:
        try:
            os.remove(p)
        except OSError:
            pass
    try:
        os.rmdir(tmpdir)
    except OSError:
        pass

    if success:
        size_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
        print(f"\n{'=' * 60}")
        print(f"  DONE: {OUT_MP4}")
        print(f"  {total_cards} cards, ~{int(duration_est // 60)}m {int(duration_est % 60)}s, {size_mb:.1f} MB")
        print(f"  OBS: Add Media Source → {os.path.basename(OUT_MP4)}, loop ON")
        print(f"{'=' * 60}")
    else:
        print(f"\n  FAILED to create MP4!")


if __name__ == "__main__":
    main()
