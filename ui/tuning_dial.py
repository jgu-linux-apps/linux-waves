"""Tuning dial under the analyser (v0.0.6): a flat radio knob, a dial scale with a needle over the span the
analyser shows, the frequency read-out and the tuning step.

Turning the knob, dragging on the scale or rolling the mouse wheel (also over the spectrum) moves the
frequency by the step. Moves are sent to the receiver at most every 150 ms and once more when the turning
stops, so a fast spin does not flood the receiver with commands."""
from __future__ import annotations

import math
import time
from collections.abc import Callable

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from core.i18n import _  # noqa: E402
from core.models import SpectrumFrame  # noqa: E402

from .draw import rounded_rect, text  # noqa: E402
from .palette import Palette  # noqa: E402

STEPS_HZ = (100, 1000, 5000, 9000, 10000, 12500, 25000, 100000)
SEND_EVERY_S = 0.15
HOLD_S = 0.8                  # after a move, the receiver's own echo of the old frequency is not shown


def step_label(hz: int) -> str:
    return f"{hz / 1000:g} kHz".replace(".", ",") if hz >= 1000 else f"{hz} Hz"


def nice_tick(span_hz: float, max_ticks: int = 8) -> float:
    raw = span_hz / max(1, max_ticks)
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


class _Knob(Gtk.DrawingArea):
    def __init__(self, dial: "TuningDial") -> None:
        super().__init__(content_width=54, content_height=54, valign=Gtk.Align.CENTER)
        self.dial = dial
        self.angle = 0.0
        self.set_draw_func(self._draw)
        self.set_cursor_from_name("grab")
        self.set_tooltip_text(_("Turn: drag up or down, or roll the mouse wheel"))
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", lambda *_a: setattr(self, "_last", 0.0))
        drag.connect("drag-update", self._drag)
        self.add_controller(drag)
        self._last = 0.0

    def _drag(self, _g: Gtk.GestureDrag, dx: float, dy: float) -> None:
        pos = dx - dy                         # up or right turns up, like a real knob
        steps = int((pos - self._last) / 7)
        if steps:
            self._last += steps * 7
            self.dial.nudge(steps)

    def turn(self, steps: int) -> None:
        self.angle = (self.angle + steps * math.radians(12)) % (2 * math.pi)
        self.queue_draw()

    def _draw(self, _a: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        p = self.dial.palette
        cx, cy, r = w / 2, h / 2, min(w, h) / 2 - 2
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        g = cairo.RadialGradient(cx - r * .3, cy - r * .3, r * .1, cx, cy, r)   # flat cap, lit from top left
        g.add_color_stop_rgba(0, *p.rgba("text_faint", .55))
        g.add_color_stop_rgba(1, *p.rgba("raised"))
        cr.set_source(g)
        cr.fill_preserve()
        cr.set_source_rgba(*p.rgba("border_hi"))
        cr.set_line_width(1.2)
        cr.stroke()
        for i in range(24):                    # grip ridges around the rim
            a = self.angle + i * math.pi / 12
            cr.move_to(cx + math.cos(a) * (r - 5), cy + math.sin(a) * (r - 5))
            cr.line_to(cx + math.cos(a) * (r - 1), cy + math.sin(a) * (r - 1))
        cr.set_source_rgba(*p.rgba("text_faint", .8))
        cr.set_line_width(1.4)
        cr.stroke()
        cr.arc(cx, cy, r * .62, 0, 2 * math.pi)
        cr.set_source_rgba(*p.rgba("panel2"))
        cr.fill()
        a = self.angle - math.pi / 2
        cr.arc(cx + math.cos(a) * r * .42, cy + math.sin(a) * r * .42, 3.2, 0, 2 * math.pi)
        cr.set_source_rgba(*p.rgba("accent"))
        cr.fill()


class TuningDial(Gtk.Box):
    def __init__(self, palette: Palette, on_tune: Callable[[float], None],
                 limits: Callable[[], tuple[float, float] | None], step_hz: int = 1000,
                 on_step: Callable[[int], None] | None = None,
                 on_scan_stop: Callable[[float, str], None] | None = None, sensitivity: str = "medium") -> None:
        super().__init__(spacing=12, css_classes=["lw-panel", "lw-tuning"])
        self.palette = palette
        self._on_tune, self._limits, self._on_step = on_tune, limits, on_step
        self.hz = 0.0
        self.span = (0.0, 0.0)
        self._held_until = 0.0
        self._last_send = 0.0
        self._send_source = 0
        self._on_scan_stop = on_scan_stop
        self._scan_settle = 0.0
        self._scan_started = 0.0

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, margin_start=14)
        left.append(Gtk.Label(label=_("TUNING"), css_classes=["lw-caps"], xalign=0))
        self.readout = Gtk.Label(label="—", css_classes=["lw-dial-readout"], xalign=0, width_chars=13)
        left.append(self.readout)
        self.append(left)

        self.scale = Gtk.DrawingArea(hexpand=True, content_height=40, valign=Gtk.Align.CENTER)
        self.scale.set_draw_func(self._draw_scale)
        self.scale.set_cursor_from_name("col-resize")
        self.scale.set_tooltip_text(_("Dial: the needle is where you listen. Click or drag to tune."))
        press = Gtk.GestureClick()
        press.connect("pressed", lambda _g, _n, x, _y: self._scale_to(x))
        self.scale.add_controller(press)
        drag = Gtk.GestureDrag()
        drag.connect("drag-update", self._scale_drag)
        self.scale.add_controller(drag)
        self._drag_x = 0.0
        drag.connect("drag-begin", lambda _g, x, _y: setattr(self, "_drag_x", x))
        self.append(self.scale)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        right.append(Gtk.Label(label=_("STEP"), css_classes=["lw-caps"]))
        self.step_drop = Gtk.DropDown(model=Gtk.StringList.new([step_label(s) for s in STEPS_HZ]),
                                      tooltip_text=_("How far one notch of the knob or the wheel moves"))
        self.step_drop.set_selected(STEPS_HZ.index(step_hz) if step_hz in STEPS_HZ else 1)
        self.step_drop.connect("notify::selected", self._step_changed)
        right.append(self.step_drop)
        self.append(right)

        # SCAN (an option the user starts): hop between signals in the span, stop on the first one heard
        scan = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        self.scan_btn = Gtk.ToggleButton(css_classes=["lw-chip", "lw-scan-btn"],
                                         tooltip_text=_("Scan this band: tunes from signal to signal and stops "
                                                        "on the first one it hears. Press again to go on to the next "
                                                        "one; turning the knob stops the scan."))
        sb = Gtk.Box(spacing=4)
        sb.append(Gtk.Image(icon_name="media-seek-forward-symbolic"))
        self.scan_label = Gtk.Label(label=_("SCAN"))
        sb.append(self.scan_label)
        self.scan_btn.set_child(sb)
        self.scan_btn.connect("toggled", self._scan_toggled)
        scan.append(self.scan_btn)
        self.sens_drop = Gtk.DropDown(model=Gtk.StringList.new([_("low"), _("medium"), _("high")]),
                                      tooltip_text=_("Sensitivity: how far above the noise a signal must be "
                                                     "(low 15 dB, medium 10 dB, high 6 dB)"))
        self.sens_drop.set_selected(("low", "medium", "high").index(sensitivity)
                                    if sensitivity in ("low", "medium", "high") else 1)
        scan.append(self.sens_drop)
        self.append(scan)
        self.knob = _Knob(self)
        self.knob.set_margin_end(14)
        self.append(self.knob)
        for w in (self.scale, self.knob):
            self.attach_wheel(w)

    # ---------------------------------------------------------------- input
    @property
    def step_hz(self) -> int:
        return STEPS_HZ[min(self.step_drop.get_selected(), len(STEPS_HZ) - 1)]

    def _step_changed(self, *_a: object) -> None:
        if self._on_step:
            self._on_step(self.step_hz)

    def attach_wheel(self, widget: Gtk.Widget) -> None:
        """Mouse wheel over this widget tunes: up = higher frequency (right), down = lower (left).
        Shift moves ten steps at a time."""
        wheel = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL
                                          | Gtk.EventControllerScrollFlags.DISCRETE)
        wheel.connect("scroll", self._wheel)
        widget.add_controller(wheel)

    def _wheel(self, ctl: Gtk.EventControllerScroll, _dx: float, dy: float) -> bool:
        steps = -int(round(dy)) or (-1 if dy > 0 else 1)
        if ctl.get_current_event_state() & Gdk.ModifierType.SHIFT_MASK:
            steps *= 10
        self.nudge(steps)
        return True

    # ---------------------------------------------------------------- scan
    @property
    def sensitivity(self) -> str:
        return ("low", "medium", "high")[min(self.sens_drop.get_selected(), 2)]

    @property
    def scanning(self) -> bool:
        return self.scan_btn.get_active()

    def _scan_toggled(self, b: Gtk.ToggleButton) -> None:
        if b.get_active():
            self._scan_started = time.monotonic()
            self._scan_settle = 0.0
            self.scan_label.set_label(_("SCANNING…"))
        else:
            self.scan_label.set_label(_("SCAN"))

    def stop_scan(self, found_hz: float = 0.0) -> None:
        if not self.scanning:
            return
        self.scan_btn.set_active(False)
        if self._on_scan_stop:
            self._on_scan_stop(found_hz, self.sensitivity)

    def _scan_frame(self, frame: SpectrumFrame) -> None:
        from modules.world_sdr.scan import SENSITIVITY_DB, level_at, next_target
        now = time.monotonic()
        if now < self._scan_settle or frame.stop_hz <= frame.start_hz:
            return                                 # the receiver is still moving to the last frequency
        thr = SENSITIVITY_DB[self.sensitivity]
        width = max(2500.0, self.step_hz * 0.8)
        if self._scan_settle and level_at(frame, self.hz, width) >= thr:
            self.stop_scan(self.hz)                # something is there: stay and listen
            return
        lim = self._limits()
        target = next_target(frame, self.hz, thr, self.step_hz, lim)
        if abs(target - self.hz) < self.step_hz / 2:          # do not stay on a spot that went quiet
            target = next_target(frame, self.hz + self.step_hz, thr, self.step_hz, lim)
        self._send_now(target)
        # dwell: a signal hop waits for the audio to arrive, a blind step moves on faster
        self._scan_settle = now + (1.2 if level_at(frame, target, width) >= thr else 0.35)

    def _send_now(self, hz: float) -> None:
        self.hz = hz
        self._held_until = time.monotonic() + HOLD_S
        self._show()
        self._send()

    def nudge(self, steps: int) -> None:
        self.stop_scan()                           # a hand on the knob takes over from the scan
        if not self.hz:
            return
        step = self.step_hz
        target = (round(self.hz / step) + steps) * step      # land on the step's grid
        self.knob.turn(steps)
        self.tune_to(target)

    def _x_to_hz(self, x: float) -> float | None:
        lo, hi = self.span
        w = self.scale.get_width()
        if hi <= lo or w <= 20:
            return None
        t = min(1.0, max(0.0, (x - 10) / (w - 20)))
        return lo + t * (hi - lo)

    def _scale_to(self, x: float) -> None:
        self.stop_scan()
        hz = self._x_to_hz(x)
        if hz is not None:
            self.tune_to(round(hz / self.step_hz) * self.step_hz)

    def _scale_drag(self, _g: Gtk.GestureDrag, dx: float, _dy: float) -> None:
        self._scale_to(self._drag_x + dx)

    # ---------------------------------------------------------------- tuning
    def tune_to(self, hz: float) -> None:
        lim = self._limits() or self.span
        if lim[1] > lim[0]:
            hz = min(max(hz, lim[0]), lim[1])
        if hz <= 0:
            return
        self.hz = hz
        self._held_until = time.monotonic() + HOLD_S
        self._show()
        now = time.monotonic()
        if now - self._last_send >= SEND_EVERY_S:
            self._send()
        elif not self._send_source:
            self._send_source = GLib.timeout_add(int(SEND_EVERY_S * 1000), self._send_later)

    def _send_later(self) -> bool:
        self._send_source = 0
        self._send()
        return GLib.SOURCE_REMOVE

    def _send(self) -> None:
        self._last_send = time.monotonic()
        self._on_tune(self.hz)

    # ---------------------------------------------------------------- data in
    def set_frame(self, frame: SpectrumFrame) -> None:
        span = (frame.start_hz, frame.stop_hz)
        changed = span != self.span
        self.span = span
        if time.monotonic() >= self._held_until and frame.marker_hz and abs(frame.marker_hz - self.hz) > 1:
            self.hz = frame.marker_hz
            changed = True
        if changed:
            self._show()
        if self.scanning:
            self._scan_frame(frame)

    def set_frequency(self, hz: float) -> None:
        if hz > 0 and time.monotonic() >= self._held_until and abs(hz - self.hz) > 1:
            self.hz = hz
            self._show()

    def set_palette(self, palette: Palette) -> None:
        self.palette = palette
        self.scale.queue_draw()
        self.knob.queue_draw()

    def _show(self) -> None:
        self.readout.set_label(f"{self.hz / 1e6:.4f} MHz".replace(".", ",") if self.hz else "—")
        self.scale.queue_draw()

    # ---------------------------------------------------------------- drawing
    def _draw_scale(self, _a: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        p = self.palette
        rounded_rect(cr, 0, 0, w, h, 6)            # the dial glass: warm, like a lit radio scale
        cr.set_source_rgba(*p.rgba("spec_bg"))
        cr.fill_preserve()
        cr.set_source_rgba(*p.rgba("amber", .07))
        cr.fill()
        lo, hi = self.span
        if hi <= lo:
            text(cr, _("No spectrum yet"), w / 2, h / 2 + 4, 12, p.rgba("text_dim"), align="center")
            return
        x0, pw = 10.0, w - 20.0
        tick = nice_tick(hi - lo)
        minor = tick / 5
        f = math.ceil(lo / minor) * minor
        while f <= hi:
            x = x0 + (f - lo) / (hi - lo) * pw
            major = abs(f / tick - round(f / tick)) < 1e-6
            cr.move_to(round(x) + .5, h - 6)
            cr.line_to(round(x) + .5, h - (18 if major else 11))
            cr.set_source_rgba(*p.rgba("amber", .9 if major else .45))
            cr.set_line_width(1)
            cr.stroke()
            needle_x = x0 + (self.hz - lo) / (hi - lo) * pw
            if major and 30 < x < w - 30 and abs(x - needle_x) > 26:     # the needle's own spot stays clear
                dec = 3 if tick >= 1000 else 4
                text(cr, f"{f / 1e6:.{dec}f}".replace(".", ","), x, 15, 11, p.rgba("amber", .9), align="center")
            f += minor
        cr.move_to(x0, h - 6.5)
        cr.line_to(x0 + pw, h - 6.5)
        cr.set_source_rgba(*p.rgba("border_hi"))
        cr.stroke()
        if lo <= self.hz <= hi:                 # the needle: where you listen
            x = x0 + (self.hz - lo) / (hi - lo) * pw
            cr.rectangle(x - 1.2, 2, 2.4, h - 4)
            cr.set_source_rgba(*p.rgba("red"))
            cr.fill()
            cr.move_to(x - 5, 2)
            cr.line_to(x + 5, 2)
            cr.line_to(x, 8)
            cr.close_path()
            cr.fill()
