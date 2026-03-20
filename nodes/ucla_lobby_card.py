"""
UCLALobbyCard — PIL-based display card for UCLA Housing lobby TVs.

One style: UCLA dark mode branding. Dark blue background, gold accents,
clean monospace text, UNOFFICIAL badge. Simple.

Output: IMAGE tensor (H×W×3 float32 0–1) for ComfyUI image pipe.

Survival guide rules applied:
  - Only stdlib at module scope
  - Deferred PIL imports inside function body
  - IS_CHANGED returns hash of input text
"""

import time


class UCLALobbyCard:
    """Renders UCLA-branded dark mode lobby display cards."""

    CATEGORY = "UCLA Daily"
    FUNCTION = "render_card"
    RETURN_TYPES = ("IMAGE", "STRING",)
    RETURN_NAMES = ("card_image", "save_path",)
    OUTPUT_NODE = False

    # UCLA brand palette
    _BG = (0, 39, 76)                 # #00274C — near-black UCLA blue
    _HEADER_BG = (0, 59, 92)          # #003B5C — UCLA dark blue
    _BLUE = (39, 116, 174)            # #2774AE — UCLA blue
    _GOLD = (255, 209, 0)             # #FFD100 — UCLA gold
    _WHITE = (255, 255, 255)
    _DIM = (160, 180, 200)            # muted text
    _BADGE_RED = (180, 40, 40)

    _FONT_BOLD = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/lato/Lato-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    _FONT_REG = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/lato/Lato-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "segment_text": ("STRING", {
                    "forceInput": True,
                    "tooltip": "Segment text from a fetcher or narrator node.",
                }),
            },
            "optional": {
                "card_width": ("INT", {
                    "default": 1920, "min": 800, "max": 3840,
                    "tooltip": "Card width in pixels.",
                }),
                "card_height": ("INT", {
                    "default": 1080, "min": 600, "max": 2160,
                    "tooltip": "Card height in pixels.",
                }),
                "title_override": ("STRING", {
                    "default": "",
                    "tooltip": "Custom title. Blank = auto-detect from segment.",
                }),
                "show_unofficial_badge": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Show UNOFFICIAL badge.",
                }),
                "save_to_disk": ("BOOLEAN", {
                    "default": False,
                    "tooltip": "Save PNG to output directory.",
                }),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return hash(kwargs.get("segment_text", ""))

    def _font(self, paths, size):
        from PIL import ImageFont
        for p in paths:
            try:
                return ImageFont.truetype(p, size)
            except (OSError, IOError):
                continue
        return ImageFont.load_default()

    def _wrap(self, text, font, max_w, draw):
        words = text.split()
        lines, cur = [], ""
        for w in words:
            test = f"{cur} {w}".strip()
            if draw.textbbox((0, 0), test, font=font)[2] <= max_w:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def render_card(self, segment_text, card_width=1920, card_height=1080,
                    title_override="", show_unofficial_badge=True,
                    save_to_disk=False):
        from PIL import Image, ImageDraw
        import numpy as np
        import os, datetime

        W, H = card_width, card_height
        s = W / 1920.0
        m = int(60 * s)  # margin

        img = Image.new("RGB", (W, H), self._BG)
        draw = ImageDraw.Draw(img)

        f_title = self._font(self._FONT_BOLD, int(96 * s))
        f_sub = self._font(self._FONT_BOLD, int(46 * s))
        f_item = self._font(self._FONT_BOLD, int(58 * s))       # event title
        f_detail = self._font(self._FONT_REG, int(46 * s))      # date/time/location
        f_badge = self._font(self._FONT_BOLD, int(32 * s))
        f_num = self._font(self._FONT_BOLD, int(52 * s))

        # ---- HEADER ----
        hdr_h = int(195 * s)
        draw.rectangle([(0, 0), (W, hdr_h)], fill=self._HEADER_BG)
        # Gold accent stripe
        draw.rectangle([(0, hdr_h - int(6 * s)), (W, hdr_h)], fill=self._GOLD)

        # Title
        title = (title_override.strip() or self._detect_title(segment_text))
        draw.text((m, int(14 * s)), title, fill=self._WHITE, font=f_title)

        # Second row: "UCLA DAILY" left, timestamp right, badge far right
        row2_y = int(114 * s)
        draw.text((m, row2_y), "UCLA DAILY", fill=self._GOLD, font=f_sub)

        ts = datetime.datetime.now().strftime("%a %b %d, %Y  •  %I:%M %p")
        tb = draw.textbbox((0, 0), ts, font=f_sub)
        ts_x = W - m - (tb[2] - tb[0])
        # If badge is on, shift timestamp left to make room
        badge_w_total = 0
        if show_unofficial_badge:
            bt = " UNOFFICIAL "
            bb = draw.textbbox((0, 0), bt, font=f_badge)
            badge_w_total = (bb[2] - bb[0]) + int(32 * s)
            ts_x = W - m - (tb[2] - tb[0]) - badge_w_total - int(12 * s)

        draw.text((ts_x, row2_y + int(6 * s)), ts, fill=self._GOLD, font=f_sub)

        # Unofficial badge — far right of row 2
        if show_unofficial_badge:
            bw = bb[2] - bb[0]
            bh = bb[3] - bb[1] + int(12 * s)
            bx = W - m - bw - int(16 * s)
            draw.rectangle([(bx, row2_y), (bx + bw + int(16 * s), row2_y + bh)],
                           fill=self._BADGE_RED)
            draw.text((bx + int(8 * s), row2_y + int(4 * s)),
                      bt, fill=self._WHITE, font=f_badge)

        # ---- BODY — 4 items max, evenly spaced to fill the card ----
        items = self._parse_items(segment_text)
        body_w = W - m * 2
        max_show = 4
        show_items = items[:max_show]
        n_items = len(show_items)

        fh = int(80 * s)
        body_top = hdr_h + int(20 * s)
        body_bottom = H - fh - int(16 * s)
        body_avail = body_bottom - body_top

        # Evenly divide available space among items
        slot_h = body_avail // max(n_items, 1)

        for idx, item in enumerate(show_items):
            y = body_top + idx * slot_h
            top = y

            # Number circle
            nr = int(32 * s)
            cx = m + nr + int(8 * s)
            cy = y + nr + int(4 * s)
            draw.ellipse([(cx - nr, cy - nr), (cx + nr, cy + nr)], fill=self._BLUE)
            ns = str(idx + 1)
            nb = draw.textbbox((0, 0), ns, font=f_num)
            draw.text((cx - (nb[2] - nb[0]) // 2, cy - (nb[3] - nb[1]) // 2 - int(2 * s)),
                      ns, fill=self._WHITE, font=f_num)

            tx = cx + nr + int(20 * s)
            avail = body_w - (tx - m)

            # Title — gold, big
            ty = y
            for tl in self._wrap(item["title"], f_item, avail, draw)[:2]:
                draw.text((tx, ty), tl, fill=self._GOLD, font=f_item)
                ty += int(58 * s)

            # Detail line — date/time/location
            detail = item.get("detail", "") or "Upcoming"
            for dl in self._wrap(detail, f_detail, avail, draw)[:1]:
                draw.text((tx, ty), dl, fill=self._DIM, font=f_detail)
                ty += int(50 * s)

            # Divider at bottom of slot + gold accent bar
            div_y = body_top + (idx + 1) * slot_h - int(6 * s)
            if idx < n_items - 1:
                draw.line([(m + int(8 * s), div_y), (W - m - int(8 * s), div_y)],
                          fill=self._BLUE, width=1)
            draw.rectangle([(m, top), (m + int(6 * s), div_y)], fill=self._GOLD)

        # ---- FOOTER ----
        fh = int(80 * s)
        ft = H - fh
        draw.rectangle([(0, ft), (W, H)], fill=self._GOLD)
        fl = "UCLA Daily  •  Powered by ComfyUI"
        fr = "6401 Wilshire Blvd  •  Miracle Mile"
        draw.text((m, ft + int(16 * s)), fl, fill=self._BG, font=f_sub)
        frb = draw.textbbox((0, 0), fr, font=f_sub)
        draw.text((W - m - (frb[2] - frb[0]), ft + int(16 * s)),
                  fr, fill=self._BG, font=f_sub)

        # ---- Tensor ----
        np_img = np.array(img).astype(np.float32) / 255.0
        try:
            import torch
            tensor = torch.from_numpy(np_img).unsqueeze(0)
        except ImportError:
            tensor = np_img[np.newaxis, ...]

        save_path = ""
        if save_to_disk:
            out_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")
            os.makedirs(out_dir, exist_ok=True)
            t = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            save_path = os.path.join(out_dir, f"ucla_lobby_{t}.png")
            img.save(save_path, "PNG")

        print(f"[UCLA Daily] Lobby card: {W}x{H}, {len(items)} items")
        return (tensor, save_path)

    def _detect_title(self, text):
        if not text:
            return "UCLA Daily"
        fl = text.strip().split("\n")[0].strip()
        if fl.startswith("[") and "]" in fl:
            return fl.strip("[]")
        if fl.lower().startswith("from "):
            return fl[5:].rstrip(":")
        return fl if len(fl) < 80 else "UCLA Daily"

    def _parse_items(self, text):
        import re
        items = []
        if not text:
            return items
        for line in text.strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            if line.startswith("[") and line.endswith("]"):
                continue
            if line.lower().startswith("from "):
                continue
            nm = re.match(r'^\s*\d+\.\s+(.+)', line)
            if nm:
                raw = nm.group(1)
                # Try: "Title (date) [type] @location"
                p = re.match(r'^(.+?)\s*\(([^)]+)\)\s*\[([^\]]*)\]\s*@(.+)$', raw)
                if p:
                    parts = [p.group(2).strip(), p.group(3).strip(), p.group(4).strip()]
                    detail = "  •  ".join(pt for pt in parts if pt)
                    items.append({"title": p.group(1).strip(), "detail": detail})
                else:
                    # Try without location: "Title (date) [type]"
                    p2 = re.match(r'^(.+?)\s*\(([^)]+)\)\s*\[([^\]]*)\]$', raw)
                    if p2:
                        parts = [p2.group(2).strip(), p2.group(3).strip()]
                        detail = "  •  ".join(pt for pt in parts if pt)
                        items.append({"title": p2.group(1).strip(), "detail": detail})
                    else:
                        items.append({"title": raw.strip(), "detail": ""})
            elif len(line) > 10 and not line.startswith("---"):
                items.append({"title": line, "detail": ""})
        return items
