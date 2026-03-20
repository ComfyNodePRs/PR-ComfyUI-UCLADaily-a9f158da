"""
Procedural art generator for UCLA Daily deep dive cards.

Generates category-specific geometric patterns using PIL drawing.
Seeded by event title hash for deterministic output.

Patterns:
  - film:        Film strip / frame grid motif
  - art:         Overlapping circles / Kandinsky-style composition
  - performance: Sound wave / rhythm bars
  - academic:    Network graph / constellation
  - wellness:    Concentric rings / ripple pattern
  - community:   Tessellated hexagons / honeycomb
  - medicine:    Double helix / molecular lattice
  - general:     UCLA geometric — interlocking chevrons
"""

import math
import random


# UCLA palette variants for proc-gen
_PALETTE = {
    "blue_dark": (0, 39, 76),
    "blue_mid": (39, 116, 174),
    "blue_light": (70, 150, 200),
    "gold": (255, 209, 0),
    "gold_dim": (180, 148, 0),
    "white_dim": (100, 120, 140),
    "accent": (0, 59, 92),
}


def generate_art(draw, x, y, w, h, category="general", seed=0, opacity_factor=0.4):
    """
    Draw procedural geometric art into an existing PIL ImageDraw context.

    Args:
        draw: PIL ImageDraw instance
        x, y: top-left corner of art region
        w, h: width and height of art region
        category: event category string
        seed: int seed for reproducibility
        opacity_factor: how prominent the art is (0.0–1.0)
    """
    rng = random.Random(seed)

    # Muted palette — art should be subtle background, not distracting
    blue = _PALETTE["blue_mid"]
    gold = _PALETTE["gold_dim"]
    accent = _PALETTE["accent"]
    dim = _PALETTE["white_dim"]

    # Thinner strokes for subtlety
    stroke = max(1, int(min(w, h) * 0.003))

    if category == "film":
        _draw_film_strip(draw, x, y, w, h, rng, blue, gold, dim, stroke)
    elif category == "art":
        _draw_circles(draw, x, y, w, h, rng, blue, gold, dim, stroke)
    elif category == "performance":
        _draw_sound_waves(draw, x, y, w, h, rng, blue, gold, dim, stroke)
    elif category == "academic":
        _draw_constellation(draw, x, y, w, h, rng, blue, gold, dim, stroke)
    elif category == "wellness":
        _draw_ripples(draw, x, y, w, h, rng, blue, gold, dim, stroke)
    elif category == "community":
        _draw_hexagons(draw, x, y, w, h, rng, blue, gold, dim, stroke)
    elif category == "medicine":
        _draw_helix(draw, x, y, w, h, rng, blue, gold, dim, stroke)
    else:
        _draw_chevrons(draw, x, y, w, h, rng, blue, gold, dim, stroke)


def _draw_film_strip(draw, x, y, w, h, rng, blue, gold, dim, stroke):
    """Film strip perforations and frame grid."""
    # Vertical film strip on the right side
    strip_w = int(w * 0.12)
    strip_x = x + w - strip_w - int(w * 0.05)

    # Sprocket holes
    hole_size = int(strip_w * 0.15)
    gap = int(h * 0.06)
    for row_y in range(y + gap, y + h - gap, gap):
        # Left sprockets
        draw.rectangle(
            [(strip_x - hole_size, row_y), (strip_x, row_y + hole_size)],
            outline=dim, width=stroke
        )
        # Right sprockets
        draw.rectangle(
            [(strip_x + strip_w, row_y), (strip_x + strip_w + hole_size, row_y + hole_size)],
            outline=dim, width=stroke
        )

    # Frame rectangles
    frame_h = int(gap * 0.7)
    for row_y in range(y + gap, y + h - gap * 2, gap):
        draw.rectangle(
            [(strip_x + int(strip_w * 0.1), row_y),
             (strip_x + int(strip_w * 0.9), row_y + frame_h)],
            outline=blue, width=stroke
        )

    # Diagonal composition lines (rule of thirds)
    for i in range(3):
        lx = x + int(w * 0.1) + rng.randint(0, int(w * 0.4))
        ly = y + rng.randint(0, int(h * 0.3))
        draw.line([(lx, ly), (lx + int(w * 0.2), ly + int(h * 0.5))],
                  fill=dim, width=stroke)


def _draw_circles(draw, x, y, w, h, rng, blue, gold, dim, stroke):
    """Overlapping circles — abstract art composition."""
    for _ in range(rng.randint(5, 9)):
        cx = x + rng.randint(int(w * 0.2), int(w * 0.9))
        cy = y + rng.randint(int(h * 0.1), int(h * 0.9))
        r = rng.randint(int(min(w, h) * 0.05), int(min(w, h) * 0.2))
        color = rng.choice([blue, gold, dim])
        draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)],
                     outline=color, width=stroke)

    # A few connecting lines
    points = [(x + rng.randint(0, w), y + rng.randint(0, h)) for _ in range(4)]
    for i in range(len(points) - 1):
        draw.line([points[i], points[i + 1]], fill=dim, width=stroke)


def _draw_sound_waves(draw, x, y, w, h, rng, blue, gold, dim, stroke):
    """Sound wave / equalizer bars."""
    n_bars = rng.randint(15, 25)
    bar_w = max(3, int(w * 0.6 / n_bars))
    base_x = x + int(w * 0.35)
    mid_y = y + h // 2

    for i in range(n_bars):
        bar_h = rng.randint(int(h * 0.05), int(h * 0.35))
        bx = base_x + i * (bar_w + 2)
        color = gold if rng.random() < 0.2 else blue
        draw.rectangle(
            [(bx, mid_y - bar_h), (bx + bar_w, mid_y + bar_h)],
            outline=color, width=stroke
        )


def _draw_constellation(draw, x, y, w, h, rng, blue, gold, dim, stroke):
    """Network graph / constellation of connected nodes."""
    nodes = []
    for _ in range(rng.randint(8, 14)):
        nx = x + rng.randint(int(w * 0.15), int(w * 0.95))
        ny = y + rng.randint(int(h * 0.1), int(h * 0.9))
        nodes.append((nx, ny))

    # Connect nearby nodes
    for i, (x1, y1) in enumerate(nodes):
        for j, (x2, y2) in enumerate(nodes):
            if i >= j:
                continue
            dist = math.hypot(x2 - x1, y2 - y1)
            if dist < min(w, h) * 0.35:
                draw.line([(x1, y1), (x2, y2)], fill=dim, width=stroke)

    # Draw node dots
    for nx, ny in nodes:
        r = rng.randint(3, 7)
        color = gold if rng.random() < 0.25 else blue
        draw.ellipse([(nx - r, ny - r), (nx + r, ny + r)], fill=color)


def _draw_ripples(draw, x, y, w, h, rng, blue, gold, dim, stroke):
    """Concentric ripple rings — meditation / wellness."""
    cx = x + int(w * 0.7)
    cy = y + int(h * 0.5)
    max_r = int(min(w, h) * 0.45)

    for i in range(6, 0, -1):
        r = int(max_r * i / 6)
        color = gold if i == 3 else blue if i % 2 == 0 else dim
        draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)],
                     outline=color, width=stroke)

    # Subtle radial lines
    for angle in range(0, 360, 45):
        rad = math.radians(angle)
        ex = cx + int(max_r * 0.9 * math.cos(rad))
        ey = cy + int(max_r * 0.9 * math.sin(rad))
        draw.line([(cx, cy), (ex, ey)], fill=dim, width=max(1, stroke - 1))


def _draw_hexagons(draw, x, y, w, h, rng, blue, gold, dim, stroke):
    """Tessellated hexagon grid — community / connection."""
    hex_r = int(min(w, h) * 0.06)
    cols = int(w / (hex_r * 1.8)) + 1
    rows = int(h / (hex_r * 1.6)) + 1

    for row in range(rows):
        for col in range(cols):
            cx = x + int(col * hex_r * 1.8) + (int(hex_r * 0.9) if row % 2 else 0)
            cy = y + int(row * hex_r * 1.55)
            if cx > x + w + hex_r or cy > y + h + hex_r:
                continue
            color = gold if rng.random() < 0.08 else blue if rng.random() < 0.3 else dim
            _hex(draw, cx, cy, hex_r, color, stroke)


def _hex(draw, cx, cy, r, color, stroke):
    """Draw a single hexagon."""
    points = []
    for i in range(6):
        angle = math.radians(60 * i - 30)
        points.append((cx + int(r * math.cos(angle)), cy + int(r * math.sin(angle))))
    draw.polygon(points, outline=color)


def _draw_helix(draw, x, y, w, h, rng, blue, gold, dim, stroke):
    """Double helix / molecular pattern."""
    cx = x + int(w * 0.75)
    amplitude = int(w * 0.08)
    n_points = 30

    strand1 = []
    strand2 = []
    for i in range(n_points):
        t = i / n_points
        py = y + int(t * h)
        offset = int(amplitude * math.sin(t * math.pi * 4))
        strand1.append((cx + offset, py))
        strand2.append((cx - offset, py))

    # Draw strands
    for i in range(len(strand1) - 1):
        draw.line([strand1[i], strand1[i + 1]], fill=blue, width=stroke + 1)
        draw.line([strand2[i], strand2[i + 1]], fill=gold, width=stroke + 1)

    # Cross-links (rungs)
    for i in range(0, n_points, 3):
        draw.line([strand1[i], strand2[i]], fill=dim, width=stroke)


def _draw_chevrons(draw, x, y, w, h, rng, blue, gold, dim, stroke):
    """UCLA geometric — interlocking chevrons / angular pattern."""
    n = rng.randint(5, 8)
    gap = h // (n + 1)

    for i in range(n):
        cy = y + (i + 1) * gap
        # Chevron pointing right
        mid_x = x + int(w * 0.7) + rng.randint(-int(w * 0.1), int(w * 0.1))
        span = int(h * 0.08) + rng.randint(0, int(h * 0.04))
        color = gold if i == n // 2 else blue if rng.random() < 0.5 else dim
        draw.line([(mid_x - int(w * 0.15), cy - span),
                   (mid_x, cy),
                   (mid_x - int(w * 0.15), cy + span)],
                  fill=color, width=stroke + 1)
