"""
UCLASlideshowExport — Renders deep dive card batch into a looping MP4.

Takes the UCLA_DATA pipeline output, renders all deep dive cards, then
stitches them into an MP4 video with configurable hold time and crossfade
transitions. Output is ready for USB playback, Chromecast, or YouTube upload.

Uses ffmpeg for video encoding (must be installed on system).

Survival guide rules:
  - Only stdlib at module scope
  - Deferred imports inside methods
  - IS_CHANGED returns current time (always re-render)
"""

import os
import time
import datetime
import subprocess
import tempfile
import shutil


class UCLASlideshowExport:
    """Exports UCLA Daily cards as a looping MP4 slideshow."""

    CATEGORY = "UCLA Daily"
    FUNCTION = "export_slideshow"
    RETURN_TYPES = ("STRING", "INT",)
    RETURN_NAMES = ("video_path", "card_count",)
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA", {
                    "tooltip": "UCLA data dict from pipeline.",
                }),
            },
            "optional": {
                "card_width": ("INT", {"default": 1920, "min": 800, "max": 3840}),
                "card_height": ("INT", {"default": 1080, "min": 600, "max": 2160}),
                "hold_seconds": ("INT", {
                    "default": 12, "min": 3, "max": 60,
                    "tooltip": "Seconds each card is displayed.",
                }),
                "fade_seconds": ("FLOAT", {
                    "default": 0.8, "min": 0.0, "max": 3.0, "step": 0.1,
                    "tooltip": "Crossfade duration between cards (0 = hard cut).",
                }),
                "max_cards": ("INT", {
                    "default": 33, "min": 1, "max": 100,
                    "tooltip": "Maximum cards in the slideshow.",
                }),
                "include_lobby_cards": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Prepend summary lobby cards before deep dive cards.",
                }),
                "loop_count": ("INT", {
                    "default": 1, "min": 1, "max": 10,
                    "tooltip": "How many times to repeat the full slideshow in the video.",
                }),
                "show_unofficial_badge": ("BOOLEAN", {"default": True}),
                "show_qr_code": ("BOOLEAN", {"default": True}),
                "enrich_descriptions": ("BOOLEAN", {"default": True}),
                "output_filename": ("STRING", {
                    "default": "",
                    "tooltip": "Custom filename (without extension). Blank = auto-timestamped.",
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    def export_slideshow(self, ucla_data,
                         card_width=1920, card_height=1080,
                         hold_seconds=12, fade_seconds=0.8,
                         max_cards=33, include_lobby_cards=True,
                         loop_count=1,
                         show_unofficial_badge=True, show_qr_code=True,
                         enrich_descriptions=True,
                         output_filename=""):
        from PIL import Image
        import numpy as np

        events = ucla_data.get("events", [])
        if not events:
            print("[UCLA Daily] No events to export.")
            return ("", 0)

        # Create temp directory for frame PNGs
        base_dir = os.path.dirname(os.path.dirname(__file__))
        out_dir = os.path.join(base_dir, "output")
        os.makedirs(out_dir, exist_ok=True)
        tmp_dir = tempfile.mkdtemp(prefix="ucla_slideshow_")

        frame_paths = []
        frame_idx = 0

        try:
            # ---- Render lobby summary cards (one per source) ----
            if include_lobby_cards:
                from nodes.ucla_lobby_card import UCLALobbyCard
                from nodes.ucla_http_utils import format_segment

                lobby = UCLALobbyCard()
                # Group events by source
                sources = {}
                for e in events:
                    src = e.get("source", "UCLA")
                    sources.setdefault(src, []).append(e)

                for src_name, src_events in sources.items():
                    # Build a fake segment text for this source
                    seg_lines = [f"[{src_name}]"]
                    for i, e in enumerate(src_events[:4]):
                        loc = e.get("location", "")
                        loc_str = f" @{loc}" if loc else ""
                        seg_lines.append(
                            f"  {i+1}. {e['title']} ({e.get('date','Upcoming')}) "
                            f"[{e.get('type','')}]{loc_str}"
                        )
                    seg_text = "\n".join(seg_lines)

                    tensor, _ = lobby.render_card(
                        seg_text,
                        card_width=card_width, card_height=card_height,
                        show_unofficial_badge=show_unofficial_badge,
                        save_to_disk=False
                    )
                    # Convert tensor to PIL
                    if hasattr(tensor, 'numpy'):
                        arr = tensor.squeeze(0).numpy()
                    else:
                        arr = np.array(tensor).squeeze(0) if len(np.array(tensor).shape) == 4 else np.array(tensor)
                    img = Image.fromarray((arr * 255).astype(np.uint8))
                    path = os.path.join(tmp_dir, f"frame_{frame_idx:04d}.png")
                    img.save(path, "PNG")
                    frame_paths.append(path)
                    frame_idx += 1

                    if frame_idx >= max_cards:
                        break

            # ---- Render deep dive cards ----
            from nodes.ucla_deep_dive import UCLADeepDiveCard
            dd = UCLADeepDiveCard()
            n_deep = min(len(events), max_cards - frame_idx)

            for i in range(n_deep):
                tensor, _ = dd.render_deep_dive(
                    ucla_data, event_index=i,
                    card_width=card_width, card_height=card_height,
                    show_unofficial_badge=show_unofficial_badge,
                    show_qr_code=show_qr_code,
                    enrich_descriptions=enrich_descriptions,
                    save_to_disk=False,
                )
                if hasattr(tensor, 'numpy'):
                    arr = tensor.squeeze(0).numpy()
                else:
                    arr = np.array(tensor).squeeze(0) if len(np.array(tensor).shape) == 4 else np.array(tensor)
                img = Image.fromarray((arr * 255).astype(np.uint8))
                path = os.path.join(tmp_dir, f"frame_{frame_idx:04d}.png")
                img.save(path, "PNG")
                frame_paths.append(path)
                frame_idx += 1

            total_cards = len(frame_paths)
            if total_cards == 0:
                print("[UCLA Daily] No cards rendered.")
                return ("", 0)

            # ---- Build ffmpeg concat with crossfades ----
            if output_filename:
                fname = output_filename.replace(" ", "_")
            else:
                fname = f"ucla_daily_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
            video_path = os.path.join(out_dir, f"{fname}.mp4")

            if fade_seconds > 0 and total_cards > 1:
                video_path = self._encode_with_fades(
                    frame_paths, video_path,
                    hold_seconds, fade_seconds,
                    card_width, card_height,
                    loop_count
                )
            else:
                video_path = self._encode_hard_cuts(
                    frame_paths, video_path,
                    hold_seconds,
                    card_width, card_height,
                    loop_count
                )

            duration = total_cards * hold_seconds * loop_count
            print(f"[UCLA Daily] Slideshow exported: {total_cards} cards, "
                  f"{duration}s total, {hold_seconds}s/card → {video_path}")
            return (video_path, total_cards)

        finally:
            # Clean up temp frames
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def _encode_hard_cuts(self, frame_paths, output_path,
                          hold_secs, w, h, loop_count):
        """Simple concat — each frame held for N seconds, no transitions."""
        # Create concat list file
        tmp_list = output_path + ".concat.txt"
        with open(tmp_list, "w") as f:
            for _ in range(loop_count):
                for p in frame_paths:
                    f.write(f"file '{p}'\n")
                    f.write(f"duration {hold_secs}\n")
            # ffmpeg needs the last file repeated without duration
            f.write(f"file '{frame_paths[-1]}'\n")

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", tmp_list,
            "-vf", f"scale={w}:{h}",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "medium",
            "-crf", "20",
            "-r", "30",
            output_path
        ]
        subprocess.run(cmd, capture_output=True, timeout=300)
        os.remove(tmp_list)
        return output_path

    def _encode_with_fades(self, frame_paths, output_path,
                           hold_secs, fade_secs, w, h, loop_count):
        """
        Encode with crossfade transitions between cards.

        Strategy: create individual clip segments with ffmpeg, then use
        xfade filter to blend between them.
        For large card counts, fall back to hard cuts (xfade gets complex).
        """
        n = len(frame_paths)

        # xfade filter chain gets unwieldy above ~15 clips
        # For larger sets, use a simpler fade-to-black approach
        if n > 15:
            return self._encode_fade_to_black(
                frame_paths, output_path,
                hold_secs, fade_secs, w, h, loop_count
            )

        # Build xfade filter chain for small sets
        # Each input is a still image held for hold_secs
        inputs = []
        for p in frame_paths:
            inputs.extend(["-loop", "1", "-t", str(hold_secs), "-i", p])

        # Build xfade filter chain
        # xfade between [0] and [1] at offset=(hold-fade), result=[tmp1]
        # xfade between [tmp1] and [2] at offset=(2*hold - 2*fade), etc.
        if n == 1:
            # Single card — just encode it
            cmd = [
                "ffmpeg", "-y",
                "-loop", "1", "-t", str(hold_secs * loop_count),
                "-i", frame_paths[0],
                "-vf", f"scale={w}:{h}",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-preset", "medium", "-crf", "20", "-r", "30",
                output_path
            ]
            subprocess.run(cmd, capture_output=True, timeout=300)
            return output_path

        filters = []
        offset = hold_secs - fade_secs
        for i in range(n - 1):
            if i == 0:
                src1 = "[0:v]"
                src2 = "[1:v]"
            else:
                src1 = f"[xf{i-1}]"
                src2 = f"[{i+1}:v]"
            out_label = f"[xf{i}]" if i < n - 2 else "[vout]"
            cur_offset = offset + i * (hold_secs - fade_secs)
            filters.append(
                f"{src1}{src2}xfade=transition=fade:duration={fade_secs}"
                f":offset={cur_offset}{out_label}"
            )

        filter_str = ";".join(filters)
        cmd = inputs + [
            "-filter_complex", filter_str,
            "-map", "[vout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-preset", "medium", "-crf", "20", "-r", "30",
            output_path
        ]
        cmd = ["ffmpeg", "-y"] + cmd[:]
        # Rebuild properly
        full_cmd = ["ffmpeg", "-y"]
        for p in frame_paths:
            full_cmd.extend(["-loop", "1", "-t", str(hold_secs), "-i", p])
        full_cmd.extend([
            "-filter_complex", filter_str,
            "-map", "[vout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-preset", "medium", "-crf", "20", "-r", "30",
            output_path
        ])

        result = subprocess.run(full_cmd, capture_output=True, timeout=300)
        if result.returncode != 0:
            # Fallback to hard cuts on error
            print(f"[UCLA Daily] xfade failed, falling back to hard cuts")
            return self._encode_hard_cuts(
                frame_paths, output_path,
                hold_secs, w, h, loop_count
            )
        return output_path

    def _encode_fade_to_black(self, frame_paths, output_path,
                              hold_secs, fade_secs, w, h, loop_count):
        """
        For large card counts: fade each card in/out to black, then concat.
        Much simpler filter graph than xfade chaining.
        """
        tmp_dir = os.path.dirname(frame_paths[0]) if frame_paths else "/tmp"
        segment_dir = tmp_dir + "_segments"
        os.makedirs(segment_dir, exist_ok=True)

        segment_paths = []
        try:
            for idx, p in enumerate(frame_paths):
                seg_path = os.path.join(segment_dir, f"seg_{idx:04d}.mp4")
                # Each segment: hold image, fade in at start, fade out at end
                fade_filter = (
                    f"scale={w}:{h},"
                    f"fade=t=in:st=0:d={fade_secs},"
                    f"fade=t=out:st={hold_secs - fade_secs}:d={fade_secs}"
                )
                cmd = [
                    "ffmpeg", "-y",
                    "-loop", "1", "-t", str(hold_secs),
                    "-i", p,
                    "-vf", fade_filter,
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-preset", "fast", "-crf", "22", "-r", "30",
                    seg_path
                ]
                subprocess.run(cmd, capture_output=True, timeout=60)
                segment_paths.append(seg_path)

            # Concat all segments
            concat_file = os.path.join(segment_dir, "concat.txt")
            with open(concat_file, "w") as f:
                for _ in range(loop_count):
                    for sp in segment_paths:
                        f.write(f"file '{sp}'\n")

            cmd = [
                "ffmpeg", "-y",
                "-f", "concat", "-safe", "0",
                "-i", concat_file,
                "-c", "copy",
                output_path
            ]
            subprocess.run(cmd, capture_output=True, timeout=300)
            return output_path

        finally:
            shutil.rmtree(segment_dir, ignore_errors=True)
