"""
UCLADeepDiveCard — Full-screen single-event detail card for lobby TV.

Layout (1920x1080):
+-----------------------------------------------------------+
| HEADER: Source | N of M | Timestamp | UNOFFICIAL          |
| ========================================================= |
|                                                     +-----+|
| [icon] EVENT TITLE (gold, large, 2 lines max)      | QR  ||
|   Date/Time  *  Event Type                          |CODE ||
|   Location Name                                     +-----+|
|   Street Address, City, CA ZIP                             |
|   Access: Free admission. Lot 36 nearby.                   |
| ---------------------------------------------------------- |
|                                                            |
| DESCRIPTION (enriched from detail page, white text)        |
| (wrapped, multi-line, fills available space)               |
|                                               [proc-gen   |
|                                                art panel]  |
| ---------------------------------------------------------- |
| CONTEXT: Factual institutional note (italic, dim)          |
|   #Tag1  #Tag2  #Tag3                                      |
| ========================================================= |
| FOOTER: UCLA Daily * ComfyUI    6401 Wilshire * Miracle Mi |
+-----------------------------------------------------------+

Output: IMAGE tensor (1, H, W, 3) float32 0-1.
Batch node wraps this to produce N cards stacked as (N, H, W, 3).
"""

import time
import os
import datetime


class UCLADeepDiveCard:
    """Renders a single deep-dive event detail card."""

    CATEGORY = "UCLA Daily"
    FUNCTION = "render_deep_dive"
    RETURN_TYPES = ("IMAGE", "STRING",)
    RETURN_NAMES = ("card_image", "save_path",)
    OUTPUT_NODE = False

    _BG = (0, 39, 76)
    _HEADER_BG = (0, 59, 92)
    _BLUE = (39, 116, 174)
    _GOLD = (255, 209, 0)
    _WHITE = (255, 255, 255)
    _DIM = (160, 180, 200)
    _BADGE_RED = (180, 40, 40)
    _ACCENT_DARK = (0, 28, 56)
    _TAG_BG = (20, 60, 100)
    _LOCATION_COLOR = (130, 170, 210)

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
    _FONT_ITALIC = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf",
        "/usr/share/fonts/truetype/lato/Lato-Italic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "ucla_data": ("UCLA_DATA", {
                    "tooltip": "UCLA data dict from pipeline.",
                }),
                "event_index": ("INT", {
                    "default": 0, "min": 0, "max": 999,
                    "tooltip": "Index of the event to render (0-based).",
                }),
            },
            "optional": {
                "card_width": ("INT", {"default": 1920, "min": 800, "max": 3840}),
                "card_height": ("INT", {"default": 1080, "min": 600, "max": 2160}),
                "show_unofficial_badge": ("BOOLEAN", {"default": True}),
                "show_qr_code": ("BOOLEAN", {"default": True}),
                "enrich_descriptions": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Fetch richer descriptions from event detail pages.",
                }),
                "save_to_disk": ("BOOLEAN", {"default": False}),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        d = kwargs.get("ucla_data", {})
        idx = kwargs.get("event_index", 0)
        events = d.get("events", [])
        if idx < len(events):
            return hash(str(events[idx]))
        return time.time()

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
        return lines or [""]

    def render_deep_dive(self, ucla_data, event_index=0,
                         card_width=1920, card_height=1080,
                         show_unofficial_badge=True, show_qr_code=True,
                         enrich_descriptions=True, save_to_disk=False):
        from PIL import Image, ImageDraw
        import numpy as np

        W, H = card_width, card_height
        s = W / 1920.0
        m = int(60 * s)

        events = ucla_data.get("events", [])
        if event_index >= len(events):
            event = {
                "title": "No Event", "date": "—",
                "description": "Event index out of range.",
                "source": "UCLA Daily", "type": "", "url": "", "location": "",
            }
        else:
            event = events[event_index]

        # ---- Enrich description from detail page ----
        if enrich_descriptions:
            try:
                from nodes.ucla_enrich import enrich_description
                enrich_description(event)
            except Exception:
                pass

        # ---- Venue lookup ----
        venue = None
        try:
            from nodes.ucla_venues import lookup_venue
            venue = lookup_venue(
                event.get("location", ""),
                event.get("source", "")
            )
        except Exception:
            pass

        # ---- Context (factual, not fluff) ----
        ctx = {"tags": ["UCLA Event"], "context_line": "", "category": "general", "access_note": ""}
        try:
            from nodes.ucla_hype import generate_context
            ctx = generate_context(event, seed=hash(event.get("title", "")) % 2**31)
        except Exception:
            pass

        # ---- QR code ----
        qr_img = None
        qr_size = int(200 * s)
        if show_qr_code and event.get("url"):
            try:
                from nodes.ucla_qr import make_qr
                qr_img = make_qr(
                    event["url"],
                    box_size=max(4, int(8 * s)),
                    border=2,
                    fill_color=(0, 39, 76),
                    back_color=(255, 255, 255),
                )
                qr_img = qr_img.resize((qr_size, qr_size), Image.LANCZOS)
            except Exception:
                qr_img = None

        # ---- Canvas ----
        img = Image.new("RGB", (W, H), self._BG)
        draw = ImageDraw.Draw(img)

        # ---- Proc-gen art (background, drawn first so text overlays) ----
        try:
            from nodes.ucla_procgen import generate_art
            art_seed = hash(event.get("title", "")) % 2**31
            # Art fills right side of the description zone
            generate_art(draw,
                         x=int(W * 0.55), y=int(H * 0.35),
                         w=int(W * 0.42), h=int(H * 0.35),
                         category=ctx.get("category", "general"),
                         seed=art_seed)
        except Exception:
            pass

        # ---- Fonts (sized for 1080p lobby TV readability) ----
        f_title = self._font(self._FONT_BOLD, int(88 * s))
        f_source = self._font(self._FONT_BOLD, int(42 * s))
        f_sub = self._font(self._FONT_BOLD, int(44 * s))
        f_meta = self._font(self._FONT_REG, int(44 * s))
        f_loc = self._font(self._FONT_BOLD, int(42 * s))
        f_addr = self._font(self._FONT_REG, int(38 * s))
        f_desc = self._font(self._FONT_REG, int(44 * s))
        f_ctx = self._font(self._FONT_ITALIC, int(36 * s))
        f_tag = self._font(self._FONT_BOLD, int(34 * s))
        f_badge = self._font(self._FONT_BOLD, int(32 * s))
        f_footer = self._font(self._FONT_BOLD, int(42 * s))
        f_counter = self._font(self._FONT_REG, int(34 * s))
        f_icon = self._font(self._FONT_BOLD, int(64 * s))

        # ═══════════════════════════════════════════
        # HEADER
        # ═══════════════════════════════════════════
        hdr_h = int(100 * s)
        draw.rectangle([(0, 0), (W, hdr_h)], fill=self._HEADER_BG)
        draw.rectangle([(0, hdr_h - int(4 * s)), (W, hdr_h)], fill=self._GOLD)

        source = event.get("source", "UCLA Daily")
        draw.text((m, int(22 * s)), source, fill=self._GOLD, font=f_source)

        ts = datetime.datetime.now().strftime("%a %b %d, %Y  •  %I:%M %p")
        tb = draw.textbbox((0, 0), ts, font=f_badge)
        ts_w = tb[2] - tb[0]

        badge_w = 0
        if show_unofficial_badge:
            bt = " UNOFFICIAL "
            bb = draw.textbbox((0, 0), bt, font=f_badge)
            badge_w = (bb[2] - bb[0]) + int(24 * s)

        ts_x = W - m - ts_w - badge_w - int(16 * s) if badge_w else W - m - ts_w
        draw.text((ts_x, int(28 * s)), ts, fill=self._DIM, font=f_badge)

        if show_unofficial_badge:
            bx = W - m - badge_w + int(4 * s)
            by = int(22 * s)
            bw = bb[2] - bb[0] + int(16 * s)
            bh = bb[3] - bb[1] + int(14 * s)
            draw.rectangle([(bx, by), (bx + bw, by + bh)], fill=self._BADGE_RED)
            draw.text((bx + int(8 * s), by + int(4 * s)), bt, fill=self._WHITE, font=f_badge)

        total = len(events)
        counter_text = f"{event_index + 1} of {total}"
        cb = draw.textbbox((0, 0), counter_text, font=f_counter)
        draw.text((W // 2 - (cb[2] - cb[0]) // 2, int(28 * s)),
                  counter_text, fill=self._DIM, font=f_counter)

        # ═══════════════════════════════════════════
        # TITLE ZONE
        # ═══════════════════════════════════════════
        y = hdr_h + int(24 * s)

        qr_x = W - m - qr_size if qr_img else W
        title_avail = (qr_x - int(24 * s) - m - int(60 * s)) if qr_img else (W - m * 2 - int(60 * s))

        if qr_img:
            qr_pad = int(10 * s)
            qr_bg_x = qr_x - qr_pad
            qr_bg_y = y - qr_pad
            draw.rectangle(
                [(qr_bg_x, qr_bg_y),
                 (qr_bg_x + qr_size + qr_pad * 2, qr_bg_y + qr_size + qr_pad * 2 + int(28 * s))],
                fill=self._ACCENT_DARK,
            )
            img.paste(qr_img, (qr_x, y), qr_img)
            scan_text = "SCAN FOR DETAILS"
            stb = draw.textbbox((0, 0), scan_text, font=f_badge)
            draw.text((qr_x + (qr_size - (stb[2] - stb[0])) // 2,
                       y + qr_size + int(4 * s)),
                      scan_text, fill=self._DIM, font=f_badge)

        # Category icon
        _CAT_ICONS = {
            "film": "▶", "performance": "♫", "art": "◆", "wellness": "✦",
            "academic": "★", "community": "●", "medicine": "+", "general": "◉",
        }
        cat = ctx.get("category", "general")
        icon_char = _CAT_ICONS.get(cat, "◉")
        draw.text((m, y + int(8 * s)), icon_char, fill=self._GOLD, font=f_icon)

        tx = m + int(70 * s)
        title_text = event.get("title", "Untitled Event")
        title_lines = self._wrap(title_text, f_title, title_avail, draw)[:2]
        for tl in title_lines:
            draw.text((tx, y), tl, fill=self._GOLD, font=f_title)
            y += int(92 * s)

        # ═══════════════════════════════════════════
        # META BLOCK — date, type, location, address
        # ═══════════════════════════════════════════
        y += int(4 * s)

        # Line 1: date + type
        meta_parts = []
        if event.get("date") and event["date"] not in ("Upcoming", "Static"):
            meta_parts.append(event["date"])
        elif event.get("date") == "Upcoming":
            meta_parts.append("Date TBA")
        if event.get("type"):
            meta_parts.append(event["type"])
        meta_text = "   |   ".join(meta_parts) if meta_parts else "UCLA Event"
        draw.text((tx, y), meta_text, fill=self._DIM, font=f_meta)
        y += int(50 * s)

        # Line 2: location name
        loc_name = ""
        if venue:
            loc_name = venue.get("name", event.get("location", ""))
        elif event.get("location"):
            loc_name = event["location"]
        if loc_name:
            draw.text((tx, y), loc_name, fill=self._LOCATION_COLOR, font=f_loc)
            y += int(48 * s)

        # Line 3: street address
        if venue and venue.get("address"):
            draw.text((tx, y), venue["address"], fill=self._DIM, font=f_addr)
            y += int(44 * s)

        # Line 4: access note (from venue db or context)
        access = ""
        if venue and venue.get("access"):
            access = venue["access"]
        elif ctx.get("access_note"):
            access = ctx["access_note"]
        if access:
            draw.text((tx, y), access, fill=self._DIM, font=f_addr)
            y += int(44 * s)

        # Divider
        y += int(10 * s)
        draw.line([(m, y), (W - m, y)], fill=self._BLUE, width=int(2 * s))
        y += int(18 * s)

        # ═══════════════════════════════════════════
        # DESCRIPTION ZONE — dynamic font sizing to fill space
        # ═══════════════════════════════════════════
        desc = event.get("description", "").strip()
        if not desc:
            desc = "No additional details available for this event."
        if " | Venue: " in desc:
            desc = desc.split(" | Venue: ")[0].strip()

        context_zone_h = int(140 * s)
        footer_h = int(80 * s)
        desc_bottom = H - footer_h - context_zone_h - int(12 * s)
        avail_h = desc_bottom - y
        desc_w = W - m * 2 - int(20 * s)
        dx = m + int(12 * s)

        # Try progressively larger font sizes until text fills the space
        # Start big and shrink only if needed
        for try_size in [72, 64, 56, 50, 44, 38]:
            try_font = self._font(self._FONT_REG, int(try_size * s))
            try_lh = int((try_size + 12) * s)
            try_lines = self._wrap(desc, try_font, desc_w, draw)
            total_text_h = len(try_lines) * try_lh
            if total_text_h <= avail_h:
                # This size fits — use it
                desc_font = try_font
                desc_lh = try_lh
                desc_lines = try_lines
                break
        else:
            # Fallback smallest
            desc_font = self._font(self._FONT_REG, int(38 * s))
            desc_lh = int(50 * s)
            desc_lines = self._wrap(desc, desc_font, desc_w, draw)

        max_desc_lines = max(1, avail_h // desc_lh)
        n_lines = min(len(desc_lines), max_desc_lines)

        # Vertically center the description text in the available space
        total_used = n_lines * desc_lh
        y_pad = (avail_h - total_used) // 2
        y += max(0, y_pad)

        for dl in desc_lines[:n_lines]:
            draw.text((dx, y), dl, fill=self._WHITE, font=desc_font)
            y += desc_lh

        if len(desc_lines) > n_lines:
            last = desc_lines[n_lines - 1].rstrip()
            if len(last) > 3:
                draw.text((dx, y - desc_lh), last + " ...",
                          fill=self._WHITE, font=desc_font)

        # URL if no QR
        url = event.get("url", "")
        if url and not qr_img:
            y = max(y, desc_bottom - int(40 * s))
            f_url = self._font(self._FONT_REG, int(28 * s))
            display_url = url if len(url) < 80 else url[:77] + "..."
            draw.text((dx, y), display_url, fill=self._BLUE, font=f_url)

        # ═══════════════════════════════════════════
        # CONTEXT ZONE — factual institutional info + tags
        # ═══════════════════════════════════════════
        context_y = H - footer_h - context_zone_h
        draw.rectangle([(0, context_y), (W, H - footer_h)], fill=self._ACCENT_DARK)
        draw.line([(m, context_y), (W - m, context_y)], fill=self._BLUE, width=int(2 * s))

        cy = context_y + int(16 * s)
        context_line = ctx.get("context_line", "")
        if context_line:
            ctx_lines = self._wrap(context_line, f_ctx, W - m * 2 - int(20 * s), draw)[:2]
            for cl in ctx_lines:
                draw.text((m + int(12 * s), cy), cl, fill=self._DIM, font=f_ctx)
                cy += int(42 * s)

        # Tags
        tags = ctx.get("tags", [])
        tag_y = cy + int(2 * s)
        tag_x = m + int(12 * s)
        for tag in tags[:4]:
            tag_text = f" #{tag} "
            ttb = draw.textbbox((0, 0), tag_text, font=f_tag)
            tw = ttb[2] - ttb[0] + int(14 * s)
            th = ttb[3] - ttb[1] + int(12 * s)
            draw.rounded_rectangle(
                [(tag_x, tag_y), (tag_x + tw, tag_y + th)],
                radius=int(12 * s),
                fill=self._TAG_BG,
            )
            draw.text((tag_x + int(7 * s), tag_y + int(4 * s)),
                      tag_text, fill=self._GOLD, font=f_tag)
            tag_x += tw + int(14 * s)

        # ═══════════════════════════════════════════
        # FOOTER
        # ═══════════════════════════════════════════
        ft = H - footer_h
        draw.rectangle([(0, ft), (W, H)], fill=self._GOLD)
        fl = "UCLA Daily  •  Powered by ComfyUI"
        fr = "6401 Wilshire Blvd  •  Miracle Mile"
        draw.text((m, ft + int(16 * s)), fl, fill=self._BG, font=f_footer)
        frb = draw.textbbox((0, 0), fr, font=f_footer)
        draw.text((W - m - (frb[2] - frb[0]), ft + int(16 * s)),
                  fr, fill=self._BG, font=f_footer)

        # Left accent bar
        draw.rectangle([(0, hdr_h), (int(8 * s), ft)], fill=self._GOLD)

        # ═══════════════════════════════════════════
        # OUTPUT
        # ═══════════════════════════════════════════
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
            idx_str = str(event_index).zfill(3)
            save_path = os.path.join(out_dir, f"ucla_deep_{idx_str}_{t}.png")
            img.save(save_path, "PNG")

        title_short = event.get("title", "?")[:40]
        print(f"[UCLA Daily] Deep dive card: {W}x{H} — \"{title_short}\"")
        return (tensor, save_path)


class UCLADeepDiveBatch:
    """
    Renders ALL events from UCLA_DATA as a batch of deep dive cards.
    Output: IMAGE tensor (N, H, W, 3) for auto-rotate display.
    """

    CATEGORY = "UCLA Daily"
    FUNCTION = "render_batch"
    RETURN_TYPES = ("IMAGE", "INT", "STRING",)
    RETURN_NAMES = ("card_batch", "card_count", "save_dir",)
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
                "max_cards": ("INT", {
                    "default": 20, "min": 1, "max": 100,
                    "tooltip": "Maximum number of deep dive cards to render.",
                }),
                "show_unofficial_badge": ("BOOLEAN", {"default": True}),
                "show_qr_code": ("BOOLEAN", {"default": True}),
                "enrich_descriptions": ("BOOLEAN", {"default": True}),
                "save_to_disk": ("BOOLEAN", {"default": False}),
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    def render_batch(self, ucla_data, card_width=1920, card_height=1080,
                     max_cards=20, show_unofficial_badge=True,
                     show_qr_code=True, enrich_descriptions=True,
                     save_to_disk=False):
        import numpy as np

        events = ucla_data.get("events", [])
        n = min(len(events), max_cards)
        if n == 0:
            blank = np.zeros((1, card_height, card_width, 3), dtype=np.float32)
            try:
                import torch
                return (torch.from_numpy(blank), 0, "")
            except ImportError:
                return (blank, 0, "")

        renderer = UCLADeepDiveCard()
        tensors = []

        for i in range(n):
            tensor, _ = renderer.render_deep_dive(
                ucla_data, event_index=i,
                card_width=card_width, card_height=card_height,
                show_unofficial_badge=show_unofficial_badge,
                show_qr_code=show_qr_code,
                enrich_descriptions=enrich_descriptions,
                save_to_disk=save_to_disk,
            )
            try:
                import torch
                if isinstance(tensor, torch.Tensor):
                    tensors.append(tensor)
                else:
                    tensors.append(torch.from_numpy(np.array(tensor)))
            except ImportError:
                tensors.append(np.array(tensor))

        try:
            import torch
            batch = torch.cat(tensors, dim=0)
        except ImportError:
            batch = np.concatenate(tensors, axis=0)

        save_dir = ""
        if save_to_disk:
            save_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")

        print(f"[UCLA Daily] Deep dive batch: {n} cards at {card_width}x{card_height}")
        return (batch, n, save_dir)
