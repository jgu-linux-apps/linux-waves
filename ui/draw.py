"""Small Cairo helpers used by the custom-drawn widgets."""
from __future__ import annotations

import math

import cairo

RGBA = tuple[float, float, float, float]


def rounded_rect(cr: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def glow_dot(cr: cairo.Context, x: float, y: float, r: float, rgb: tuple[float, float, float],
             halo: float = 3.2, strength: float = 0.55) -> None:
    g = cairo.RadialGradient(x, y, 0, x, y, r * halo)
    g.add_color_stop_rgba(0, *rgb, strength)
    g.add_color_stop_rgba(1, *rgb, 0)
    cr.set_source(g)
    cr.arc(x, y, r * halo, 0, 2 * math.pi)
    cr.fill()
    cr.set_source_rgb(*rgb)
    cr.arc(x, y, r, 0, 2 * math.pi)
    cr.fill()


def text(cr: cairo.Context, s: str, x: float, y: float, size: float, rgba: RGBA, *, bold: bool = False,
         align: str = "left", family: str = "Ubuntu Sans") -> float:
    """Simple single-line label; returns its width. y is the baseline."""
    cr.select_font_face(family, cairo.FONT_SLANT_NORMAL,
                        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    ext = cr.text_extents(s)
    if align == "center":
        x -= ext.x_advance / 2
    elif align == "right":
        x -= ext.x_advance
    cr.set_source_rgba(*rgba)
    cr.move_to(x, y)
    cr.show_text(s)
    return ext.x_advance
