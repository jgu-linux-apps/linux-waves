"""Custom-drawn controls: the PTT button, S-meter, level meters and the logo mark."""
from __future__ import annotations

import math
from collections.abc import Callable

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from core.i18n import _  # noqa: E402
from core.models import RadioState  # noqa: E402

from .draw import glow_dot, text  # noqa: E402
from .palette import Palette, lerp  # noqa: E402


class PTTButton(Gtk.DrawingArea):
    """Big round push-to-talk key. Press-and-hold transmits; the controller enforces release safety.

    The widget reports only press and release. A drag gesture is used, not a click gesture: GtkGestureClick
    emits "stopped" when its double-click timeout (about half a second) runs out, which ended TX while the
    button was still held. A drag has no timeout: "drag-begin" is the press, "drag-end" the release, wherever
    the pointer is, and ``cancel`` (e.g. a grab broken by a dialog) is treated as a release."""

    SIZE = 236
    PLAIN_MIN, PLAIN_SIZE = 210, 310

    def __init__(self, palette: Palette, on_press: Callable[[], None], on_release: Callable[[], None],
                 plain: bool = False) -> None:
        """``plain`` (Talk on a real server): "TALKING" instead of "ON AIR", and room for rings around the key."""
        self.plain = plain
        super().__init__(content_width=self.SIZE, content_height=self.SIZE)
        self.palette = palette
        self.state = RadioState.IDLE
        self.held = False
        self._on_press, self._on_release = on_press, on_release
        self._phase = 0.0
        self.set_focusable(True)
        self.set_halign(Gtk.Align.CENTER)
        self.set_accessible_role(Gtk.AccessibleRole.BUTTON)
        self.update_property([Gtk.AccessibleProperty.LABEL], [_("Push to talk (hold, or hold Space)")])
        self.set_tooltip_text(None if plain else _("Hold to talk (demo: no audio is sent). Keyboard: hold Space."))
        self.set_cursor_from_name("pointer")
        g = Gtk.GestureDrag(button=Gdk.BUTTON_PRIMARY)
        g.connect("drag-begin", self._pressed)
        g.connect("drag-end", self._released)
        g.connect("cancel", lambda *_: self._released())
        self.add_controller(g)
        self.gesture = g
        self.set_draw_func(self._draw)
        self.add_tick_callback(self._tick)

    def do_measure(self, orientation: Gtk.Orientation, for_size: int) -> tuple[int, int, int, int]:
        """The plain key gets smaller in a low window; the other one has a fixed size."""
        return (self.PLAIN_MIN, self.PLAIN_SIZE, -1, -1) if self.plain else (self.SIZE, self.SIZE, -1, -1)

    def _radius(self, w: float, h: float) -> float:
        return min(w, h) / 2 * (.78 if self.plain else 1) - 4

    def _pressed(self, _g: object = None, x: float | None = None, y: float | None = None) -> None:
        if self.plain and x is not None and y is not None and \
                math.hypot(x - self.get_width() / 2, y - self.get_height() / 2) > self._radius(self.get_width(), self.get_height()) + 4:
            return                            # beside the key, where the rings are drawn
        self.grab_focus()
        if not self.held:
            self.held = True
            self._on_press()
            self.queue_draw()

    def _released(self, *_a: object) -> None:
        if self.held:
            self.held = False
            self._on_release()
            self.queue_draw()

    def set_state(self, state: RadioState) -> None:
        self.state = state
        if state is not RadioState.TX:
            self.held = False
        self.queue_draw()

    def set_palette(self, palette: Palette) -> None:
        self.palette = palette
        self.queue_draw()

    def _tick(self, _w: Gtk.Widget, clock: Gdk.FrameClock) -> bool:
        if self.state in (RadioState.TX, RadioState.RX):
            self._phase = (clock.get_frame_time() / 1e6) % 1.2 / 1.2
            self.queue_draw()
        return True

    def _draw(self, _a: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        p = self.palette
        cx, cy = w / 2, h / 2
        R = self._radius(w, h)
        st = self.state
        pressed = self.held or st is RadioState.TX

        ring_col = {RadioState.TX: p["red"], RadioState.RX: p["green"],
                    RadioState.OFFLINE: p["text_faint"]}.get(st, p["accent"])
        if self.plain and st is RadioState.TX:                     # waves running away from the key
            for late in (0, .5):
                u = (self._phase + late) % 1
                cr.set_line_width(3)
                cr.set_source_rgba(*ring_col, .7 * (1 - u))
                cr.arc(cx, cy, R + u * (min(w, h) / 2 - R - 2), 0, 2 * math.pi)
                cr.stroke()
        # outer illuminated ring
        glow = .35 + (.35 * math.sin(self._phase * 2 * math.pi) if st in (RadioState.TX, RadioState.RX) else 0)
        g = cairo.RadialGradient(cx, cy, R * .86, cx, cy, R + 4)
        g.add_color_stop_rgba(0, *ring_col, 0)
        g.add_color_stop_rgba(.75, *ring_col, glow)
        g.add_color_stop_rgba(1, *ring_col, 0)
        cr.set_source(g)
        cr.arc(cx, cy, R + 4, 0, 2 * math.pi)
        cr.fill()
        cr.set_line_width(2)
        cr.set_source_rgba(*ring_col, .9)
        cr.arc(cx, cy, R - 2, 0, 2 * math.pi)
        cr.stroke()

        # metal bezel
        bez = R * .90
        mg = cairo.LinearGradient(cx, cy - bez, cx, cy + bez)
        if p.dark:
            mg.add_color_stop_rgb(0, .32, .35, .38)
            mg.add_color_stop_rgb(.5, .10, .12, .14)
            mg.add_color_stop_rgb(1, .22, .24, .27)
        else:
            mg.add_color_stop_rgb(0, .97, .98, .99)
            mg.add_color_stop_rgb(.5, .70, .74, .78)
            mg.add_color_stop_rgb(1, .88, .90, .92)
        cr.set_source(mg)
        cr.arc(cx, cy, bez, 0, 2 * math.pi)
        cr.fill()

        # red dome (darker and slightly smaller while pressed, like a real key travelling in)
        dome = R * (.78 if pressed else .80)
        base = p["red"] if st is not RadioState.OFFLINE else (.45, .45, .47)
        light = lerp(base, (1, 1, 1), .35)
        dark = lerp(base, (0, 0, 0), .55)
        dy = 2 if pressed else 0
        rg = cairo.RadialGradient(cx - dome * .3, cy - dome * .45 + dy, dome * .1, cx, cy + dy, dome)
        rg.add_color_stop_rgb(0, *(lerp(light, base, .3) if not pressed else base))
        rg.add_color_stop_rgb(.65, *base if not pressed else lerp(base, dark, .3))
        rg.add_color_stop_rgb(1, *dark)
        cr.set_source(rg)
        cr.arc(cx, cy + dy, dome, 0, 2 * math.pi)
        cr.fill()
        # specular highlight
        hg = cairo.LinearGradient(cx, cy - dome, cx, cy)
        hg.add_color_stop_rgba(0, 1, 1, 1, .30 if not pressed else .12)
        hg.add_color_stop_rgba(1, 1, 1, 1, 0)
        cr.set_source(hg)
        cr.save()
        cr.translate(cx, cy - dome * .42 + dy)
        cr.scale(dome * .78, dome * .5)
        cr.arc(0, 0, 1, 0, 2 * math.pi)
        cr.restore()
        cr.fill()
        cr.set_source_rgba(0, 0, 0, .35)
        cr.set_line_width(1.5)
        cr.arc(cx, cy + dy, dome, 0, 2 * math.pi)
        cr.stroke()

        # microphone glyph
        cr.save()
        cr.translate(cx, cy - dome * .40 + dy)
        k = dome / 95
        cr.scale(k, k)
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(5)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.new_sub_path()
        cr.arc(0, -14, 10, math.pi, 0)
        cr.line_to(10, 4)
        cr.arc(0, 4, 10, 0, math.pi)
        cr.close_path()
        cr.fill()
        cr.arc(0, 2, 18, 0.15, math.pi - 0.15)
        cr.stroke()
        cr.move_to(0, 20)
        cr.line_to(0, 28)
        cr.stroke()
        cr.move_to(-9, 29)
        cr.line_to(9, 29)
        cr.stroke()
        cr.restore()

        label = {RadioState.TX: _("TALKING") if self.plain else _("ON AIR"), RadioState.OFFLINE: _("OFFLINE")}.get(st, _("TALK"))
        text(cr, label, cx, cy + dome * .30 + dy, dome * .25, (1, 1, 1, 1), bold=True, align="center")
        if not self.plain:
            text(cr, _("PUSH TO TALK"), cx, cy + dome * .52 + dy, dome * .105, (1, 1, 1, .92), bold=True, align="center")
        if self.has_visible_focus():
            cr.set_source_rgba(*p.rgba("accent", .8))
            cr.set_line_width(1.5)
            cr.set_dash([3, 3])
            cr.arc(cx, cy, R + 1, 0, 2 * math.pi)
            cr.stroke()


class SMeter(Gtk.DrawingArea):
    """Receiver S-meter scale with segmented bar (demo value)."""

    def __init__(self, palette: Palette) -> None:
        super().__init__(content_width=170, content_height=62, hexpand=True)
        self.palette = palette
        self.level = 0.86          # 0..1 over the scale
        self.set_draw_func(self._draw)
        self.set_accessible_role(Gtk.AccessibleRole.METER)

    def set_level(self, level: float) -> None:
        self.level = max(0.0, min(1.0, level))
        self.queue_draw()

    def set_palette(self, palette: Palette) -> None:
        self.palette = palette
        self.queue_draw()

    def _draw(self, _a: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        p = self.palette
        marks = [("S1", 0.0), ("3", .14), ("5", .28), ("7", .42), ("9", .56), ("+20", .76), ("+40", .96)]
        x0, x1 = 6.0, w - 8.0
        bars = 64
        base_y = h - 6
        for i in range(bars):
            t = i / (bars - 1)
            x = x0 + t * (x1 - x0)
            on = t <= self.level
            col = p["green"] if t < .56 else lerp(p["amber"], p["red"], min(1, (t - .56) / .3))
            hgt = 10 + 14 * t if t < .56 else 26
            cr.rectangle(x, base_y - hgt, max(1.6, (x1 - x0) / bars * .55), hgt)
            cr.set_source_rgba(*col, 1 if on else .18)
            cr.fill()
        for label, t in marks:
            if w < 230 and label in ("3", "7"):
                continue                     # keep the scale readable in a narrow window
            x = x0 + t * (x1 - x0)
            col = p.rgba("red") if label.startswith("+") else p.rgba("green")
            text(cr, label, x, 14, 14 if label == "S1" else 13, col, bold=True, align="center" if t > 0 else "left")


class LevelMeter(Gtk.DrawingArea):
    """Thin horizontal level bar (demo animation only, no audio device is read)."""

    def __init__(self, palette: Palette, color_key: str) -> None:
        super().__init__(content_height=10, hexpand=True, valign=Gtk.Align.CENTER)
        self.palette = palette
        self.color_key = color_key
        self.value = 0.0
        self.set_draw_func(self._draw)
        self.set_accessible_role(Gtk.AccessibleRole.METER)

    def set_value(self, v: float) -> None:
        v = max(0.0, min(1.0, v))
        if abs(v - self.value) > .004:
            self.value = v
            self.queue_draw()

    def set_palette(self, palette: Palette) -> None:
        self.palette = palette
        self.queue_draw()

    def _draw(self, _a: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        p = self.palette
        y = h / 2 - 2.5
        cr.set_source_rgb(*p["raised"])
        cr.rectangle(0, y, w, 5)
        cr.fill()
        if self.value > 0:
            col = p[self.color_key]
            g = cairo.LinearGradient(0, 0, w, 0)
            g.add_color_stop_rgb(0, *lerp(col, p["panel"], .35))
            g.add_color_stop_rgb(1, *col)
            cr.set_source(g)
            cr.rectangle(0, y, w * self.value, 5)
            cr.fill()


class LogoMark(Gtk.DrawingArea):
    """Antenna mast with radio waves, drawn to match the app icon."""

    def __init__(self, palette: Palette, size: int = 46) -> None:
        super().__init__(content_width=size, content_height=size, valign=Gtk.Align.CENTER)
        self.palette = palette
        self.set_draw_func(self._draw)

    def set_palette(self, palette: Palette) -> None:
        self.palette = palette
        self.queue_draw()

    def _draw(self, _a: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        p = self.palette
        s = min(w, h) / 48
        cr.scale(s, s)
        g = cairo.LinearGradient(0, 0, 48, 48)
        g.add_color_stop_rgb(0, *p["accent"])
        g.add_color_stop_rgb(1, *p["teal"])
        cr.set_source(g)
        cr.set_line_width(2.6)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.move_to(24, 17)
        cr.line_to(13, 46)
        cr.move_to(24, 17)
        cr.line_to(35, 46)
        cr.move_to(17.5, 34)
        cr.line_to(30.5, 34)
        cr.move_to(15.5, 40)
        cr.line_to(32.5, 40)
        cr.move_to(19.5, 28)
        cr.line_to(28.5, 46)
        cr.move_to(28.5, 28)
        cr.line_to(19.5, 46)
        cr.stroke()
        for r in (7, 13, 19):
            cr.arc(24, 13, r, math.radians(200), math.radians(250))
            cr.stroke()
            cr.arc(24, 13, r, math.radians(290), math.radians(340))
            cr.stroke()
        glow_dot(cr, 24, 13, 3.2, p["accent"], halo=2.5)
