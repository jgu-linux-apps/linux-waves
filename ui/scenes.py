"""Small animated pictures on the Listen and Talk cards (v0.0.12): train, ship, plane, two people talking, truck, globe.

They are drawn with Cairo in the colours of the palette. A picture moves slowly, and faster while somebody is talking
there (``set_lively``). It stands still when its page or window cannot be seen, and always when animations are switched
off in the system settings."""
from __future__ import annotations

import math
import time
from collections.abc import Callable
from functools import lru_cache

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gsk", "4.0")
from gi.repository import GLib, Gsk, Gtk  # noqa: E402

from .draw import rounded_rect  # noqa: E402
from .palette import Palette  # noqa: E402

H = 112.0                       # height of the drawings; the width follows the widget, centred on MID
MID = 200.0
TICK_MS = 50
CALM, LIVELY = .4, 1.3          # speed of time in the picture
START = 4.0                     # seconds into the picture: what stands still when animations are off


@lru_cache(maxsize=64)
def _path(d: str) -> Gsk.Path:
    return Gsk.Path.parse(d)


class Pen:
    """The Cairo context in drawing units, with palette colours. ``x0``..``x1`` is what can be seen."""

    def __init__(self, cr: cairo.Context, palette: Palette, x0: float, x1: float) -> None:
        self.cr, self.p, self.x0, self.x1 = cr, palette, x0, x1

    def fill(self, d: str, color: str, alpha: float = 1.0) -> None:
        self.cr.new_path()
        _path(d).to_cairo(self.cr)
        self.cr.set_source_rgba(*self.p.rgba(color, alpha))
        self.cr.fill()

    def line(self, d: str, color: str, alpha: float = 1.0, width: float = 1.0) -> None:
        self.cr.new_path()
        _path(d).to_cairo(self.cr)
        self.cr.set_source_rgba(*self.p.rgba(color, alpha))
        self.cr.set_line_width(width)
        self.cr.stroke()

    def dot(self, x: float, y: float, r: float, color: str, alpha: float = 1.0) -> None:
        self.cr.new_path()
        self.cr.arc(x, y, r, 0, 2 * math.pi)
        self.cr.set_source_rgba(*self.p.rgba(color, alpha))
        self.cr.fill()

    def across(self, y: float, color: str, alpha: float = 1.0, width: float = 1.0) -> None:
        self.line(f"M{self.x0 - 1:.0f} {y}H{self.x1 + 1:.0f}", color, alpha, width)

    def at(self, x: float, y: float, draw: Callable[[], None], angle: float = 0.0, sx: float = 1.0) -> None:
        self.cr.save()
        self.cr.translate(x, y)
        self.cr.rotate(math.radians(angle))
        self.cr.scale(sx, 1)
        draw()
        self.cr.restore()

    def tile(self, step: float, gone: float, draw: Callable[[], None]) -> None:
        """The same thing every ``step`` units over the whole width, moved left by ``gone``."""
        x = math.floor(self.x0 / step - 1) * step - gone % step
        while x < self.x1 + step:
            self.at(x, 0, draw)
            x += step


    def ground(self, step: float, gone: float, top: float, bump: str, color: str, alpha: float = 1.0) -> None:
        """Hills or water: ``bump`` every ``step`` units, down to the bottom. One path, so there are no seams."""
        x = math.floor(self.x0 / step - 1) * step
        n = math.ceil((self.x1 - x) / step) + 2
        self.at(-(gone % step), 0, lambda: self.fill(f"M{x:.0f} {top}{bump * n}V{H:.0f}H{x:.0f}z", color, alpha))


def _swing(t: float, period: float) -> float:
    """-1..1 and back in ``period`` seconds."""
    return math.sin(2 * math.pi * t / period)


def _hills(p: Pen, t: float) -> None:
    p.ground(260, t * 18, 78, "q65-34 130 0t130 0", "text_dim", .16)


def _waves(p: Pen, t: float, late: float) -> None:
    """Three radio waves at the origin, lit one after the other."""
    p.cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for i, d in enumerate(("M0-8q8 8 0 16", "M12-14q14 14 0 28", "M24-20q20 20 0 40")):
        u = (t * .8 - late - i * .15) % 1
        p.line(d, "accent", .12 + .88 * max(0.0, 1 - abs(u - .3) / .35), 3.5)
    p.cr.set_line_cap(cairo.LINE_CAP_BUTT)


def _windows(x: float, n: int) -> str:
    return "".join(f"M{x + i * 24} 60h17v13h-17z" for i in range(n))


def train(p: Pen, t: float) -> None:
    _hills(p, t)
    p.tile(110, t * 73, lambda: p.line("M20 100V30M4 34H36", "text_dim", .45))
    p.across(34, "text_dim", .45)
    p.across(100, "text_dim", 1, 2)
    p.tile(24, t * 73, lambda: p.fill("M0 101h12v4h-12z", "text_dim", .6))

    def body() -> None:
        p.fill("M62 94V60q0-9 9-9h89v43zM165 51h92v43h-92zM262 51h50q24 6 34 32v11h-84z", "accent")
        p.fill(_windows(74, 3) + _windows(174, 3) + _windows(270, 2) + "M318 60h4q10 4 14 13h-18z", "panel")
        p.line("M62 80H345", "panel", .5, 2)
        p.dot(343, 86, 3, "amber")
        p.line("M200 51l8-14h10M218 37H196", "accent", 1, 2)
    p.at(0, -.6 * abs(_swing(t, 1.1)), body)


def ship(p: Pen, t: float) -> None:
    p.dot(330, 26, 10, "amber", .7)
    p.at(0, 2 * _swing(t, 3.2), lambda: p.line("M70 28q6-7 11 0q6-7 11 0M104 40q5-6 9 0q5-6 9 0", "text_dim", 1, 2))
    wave = "q15-8 30 0t30 0"
    p.ground(60, t * 12, 90, wave, "accent", .28)

    def hull() -> None:
        p.cr.translate(-200, -90)
        p.fill("M100 72H306l-22 27H124zM142 52h28v17h-28zM206 52h28v17h-28zM174 33h28v17h-28zM250 28h28v41h-28zM258 16h9v12h-9z",
               "accent")
        p.fill("M174 52h28v17h-28z", "accent", .65)
        p.fill("M255 34h18v6h-18zM255 45h18v6h-18z", "panel")
    p.at(200, 89 - _swing(t + 1, 8), hull, 2.4 * _swing(t, 8))
    p.ground(60, t * 20, 95, wave, "accent_strong")


def plane(p: Pen, t: float) -> None:
    def clouds() -> None:
        p.fill("M60 36q2-12 15-10 8-11 19-2 13-2 13 12zM250 26q2-10 13-8 7-9 16-2 11-1 11 10z", "text_dim", .28)
    p.tile(400, t * 15, clouds)
    p.across(104, "text_dim", .6, 2)
    lamp = math.ceil((p.x0 - 15) / 37)
    while (x := 15 + lamp * 37) < p.x1:
        p.dot(x, 104, 2.4, "amber", .62 + .38 * _swing(t + .7 * (lamp % 2), 1.4))
        lamp += 1
    p.fill("M352 104V66h-5l3-12h16l3 12h-5v38z", "text_dim", .5)

    def body() -> None:
        p.fill("M0 0q-12-2-17-24h11l15 15h72q25 2 30 10-4 8-30 8H14Q4 8 0 0zM38 5H60L38 32H27zM42-9H56L43-25H34z", "accent")
        p.fill("M30-4h5v5h-5zM42-4h5v5h-5zM54-4h5v5h-5zM66-4h5v5h-5zM92-4h9l6 5H92z", "panel")
    u = min(1.0, t / 8 % 1 / .85)               # the rest of the time the sky is empty
    start, up, end = p.x0 - 120, 60.0, p.x1 + 30
    x = start + (end - start) * u ** 1.25
    climb = max(0.0, (x - up) / (end - up))
    p.at(x, 82 - 135 * climb ** 1.4, body, -16 * min(1.0, climb * 5))


def people(p: Pen, t: float) -> None:
    p.ground(400, 0, 104, "q100-16 200 0t200 0", "text_dim", .18)

    def person() -> None:
        p.dot(0, 46, 13, "accent")
        p.fill("M-24 112q0-46 24-46t24 46z", "accent")
        p.cr.set_line_cap(cairo.LINE_CAP_ROUND)
        p.line("M12 80L26 62", "accent", 1, 9)
        p.cr.set_line_cap(cairo.LINE_CAP_BUTT)
        rounded_rect(p.cr, 21, 42, 12, 24, 3)
        p.cr.set_source_rgba(*p.p.rgba("text"))
        p.cr.fill()
        p.line("M30 42V24", "text", 1, 3)
        p.fill("M24 46h6v5h-6z", "accent")
    p.at(84, 0, person)
    p.at(316, 0, person, sx=-1)
    # one talks, then the other answers
    turn = t / 5 % 1
    if turn < .5:
        p.at(130, 34, lambda: _waves(p, t, 0))
    else:
        p.at(270, 34, lambda: _waves(p, t, 0), sx=-1)


def truck(p: Pen, t: float) -> None:
    _hills(p, t)
    p.tile(110, t * 60, lambda: p.line("M20 96V52l8-6h12", "text_dim", .4))
    p.across(97, "text_dim", 1, 2)
    p.tile(48, t * 60, lambda: p.fill("M0 103h22v3h-22z", "text_dim", .7))

    def body() -> None:
        rounded_rect(p.cr, 96, 38, 138, 46, 4)
        p.cr.set_source_rgba(*p.p.rgba("accent"))
        p.cr.fill()
        p.line("M96 70H234", "panel", .5, 2)
        p.fill("M240 84V50q0-6 6-6h24q8 0 12 9l8 14q10 2 10 9v8z", "accent")
        p.fill("M252 52h16q5 0 8 6l5 10h-29z", "panel")
        p.line("M246 44Q238 26 232 16", "text", 1, 2.5)
        p.dot(298, 76, 3, "amber")
    p.at(0, -.8 * abs(_swing(t, .9)), body)
    for x in (122, 148, 212, 274):
        p.dot(x, 88, 11.5, "panel")
        p.dot(x, 88, 8.5, "text")
        p.at(x, 88, lambda: p.line("M-5 0H5M0-5V5", "panel", .45, 1.5), t * 340)
    p.at(224, 18, lambda: (p.cr.scale(.8, .8), _waves(p, t, 0)), sx=-1)


def globe(p: Pen, t: float) -> None:
    for i, (x, y) in enumerate(((40, 24), (96, 60), (70, 90), (330, 20), (370, 66), (300, 92), (-60, 50), (460, 34),
                                (-130, 84), (530, 80))):
        p.dot(x, y, 1.7, "text_dim", .5 + .25 * _swing(t + i, 4))
    p.dot(200, 60, 44, "accent", .25)
    p.cr.save()
    p.cr.new_path()
    p.cr.arc(200, 60, 44, 0, 2 * math.pi)
    p.cr.clip()
    p.tile(130, t * 11, lambda: p.fill(
        "M20 30q14-12 30-6t18 10-14 12-10 16-18-10T20 30zM72 64q16-8 26 2t-6 24-18-6-2-20zM104 28q16-8 30 0t6 14-22 6-14-20z",
        "accent"))
    p.cr.restore()
    p.cr.new_path()
    p.cr.arc(200, 60, 44, 0, 2 * math.pi)
    p.cr.set_source_rgba(*p.p.rgba("accent"))
    p.cr.set_line_width(2)
    p.cr.stroke()

    def satellite() -> None:
        p.fill("M-6-3h12v7h-12z", "text")
        p.fill("M-20-3h12v6h-12zM8-3h12v6h-12z", "accent")
    a = math.radians(t * 26 - 125)                 # a flat orbit: always inside the picture, behind the globe at the top
    x, y = 200 + 96 * math.cos(a), 58 + 34 * math.sin(a)
    if math.sin(a) > 0 or math.hypot(x - 200, y - 60) > 58:
        p.at(x, y, satellite, 12 * math.cos(a))


SCENES: dict[str, Callable[[Pen, float], None]] = {"rail": train, "sea": ship, "air": plane,
                                                   "talk": people, "cb": truck, "world": globe}


class _Clock:
    """One timer for all pictures on the screen, so that they are repainted together. No picture: no timer."""

    def __init__(self) -> None:
        self.scenes: list[Moving] = []
        self._timer = 0
        self._last = 0.0

    def set(self, scene: "Moving", on: bool) -> None:
        if on and scene not in self.scenes:
            self.scenes.append(scene)
        elif not on and scene in self.scenes:
            self.scenes.remove(scene)
        if self.scenes and not self._timer:
            self._last = time.monotonic()
            self._timer = GLib.timeout_add(TICK_MS, self._tick)

    def _tick(self) -> bool:
        if not self.scenes:
            self._timer = 0
            return GLib.SOURCE_REMOVE
        now = time.monotonic()
        dt, self._last = min(.2, now - self._last), now
        for scene in self.scenes:
            scene.step(dt)
        return GLib.SOURCE_CONTINUE


CLOCK = _Clock()


class Moving(Gtk.DrawingArea):
    """A small drawing that moves while it can be seen and animations are allowed."""

    def __init__(self, palette: Palette) -> None:
        super().__init__()
        self.set_accessible_role(Gtk.AccessibleRole.PRESENTATION)
        self.palette = palette
        self.t = START                   # adds up small steps, so a change of speed never makes the picture jump
        self._window: Gtk.Window | None = None
        self._watch = 0
        self.set_draw_func(lambda _a, cr, w, h: self.draw(cr, w, h) if w > 0 and h > 0 else None)
        self.connect("map", self._mapped)
        self.connect("unmap", self._unmapped)
        self._settings = Gtk.Settings.get_default()

    @property
    def moving(self) -> bool:
        return self in CLOCK.scenes

    def set_palette(self, palette: Palette) -> None:
        self.palette = palette
        self.queue_draw()

    def _mapped(self, *_a: object) -> None:
        root = self.get_root()
        self._window = root if isinstance(root, Gtk.Window) else None
        if self._window is not None:
            self._watch = self._window.connect("notify::suspended", self._decide)      # minimised or covered
        self._watch_settings = self._settings.connect("notify::gtk-enable-animations", self._decide)
        self._decide()

    def _unmapped(self, *_a: object) -> None:
        if self._window is not None:
            self._window.disconnect(self._watch)
            self._window = None
        self._settings.disconnect(self._watch_settings)
        CLOCK.set(self, False)

    def _decide(self, *_a: object) -> None:
        CLOCK.set(self, self._settings.props.gtk_enable_animations
                  and not (self._window is not None and self._window.props.suspended))

    def step(self, dt: float) -> None:
        raise NotImplementedError

    def draw(self, cr: cairo.Context, w: int, h: int) -> None:
        raise NotImplementedError


class Scene(Moving):
    def __init__(self, name: str, palette: Palette, height: int = 128, least: int = 0) -> None:
        self._heights = (least or height, height)
        self._scene = SCENES[name]
        self.lively = False
        self._speed = CALM
        super().__init__(palette)
        self.set_hexpand(True)

    def do_measure(self, orientation: Gtk.Orientation, _for: int) -> tuple[int, int, int, int]:
        """The full height where there is room, less in a low window."""
        return (*(self._heights if orientation is Gtk.Orientation.VERTICAL else (0, 0)), -1, -1)

    def set_lively(self, on: bool) -> None:
        self.lively = on

    def step(self, dt: float) -> None:
        goal = LIVELY if self.lively else CALM
        self._speed += (goal - self._speed) * min(1.0, dt * 2)
        self.t += dt * self._speed
        self.queue_draw()

    def draw(self, cr: cairo.Context, w: int, h: int) -> None:
        rounded_rect(cr, 0, 0, w, h, 10)
        cr.clip()
        sky = cairo.LinearGradient(0, 0, 0, h)
        sky.add_color_stop_rgb(0, *self.palette["accent_soft"])
        sky.add_color_stop_rgb(1, *self.palette["raised"])
        cr.set_source(sky)
        cr.paint()
        k = h / H
        cr.scale(k, k)
        cr.translate(w / k / 2 - MID, 0)
        half = w / k / 2
        self._scene(Pen(cr, self.palette, MID - half, MID + half), self.t)
