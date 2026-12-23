"""RADIO SPECTRUM: spectrum trace and waterfall for SpectrumFrame data: real rows from a connected KiwiSDR
(v0.0.5) or the synthetic demo. The source is always labelled; synthetic data are never shown as received.

Frames arrive through the event bus from the async runner thread; this widget only stores the latest one
and appends a waterfall row, then redraws. The waterfall is a ring buffer in an image surface: one new row
per frame is written into the pixel data, nothing is scrolled or copied."""
from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import replace

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import SpectrumFrame, SpectrumSource  # noqa: E402

from .draw import rounded_rect, text  # noqa: E402
from .palette import Palette, colormap  # noqa: E402

DB_TOP, DB_BOTTOM = -22.0, -96.0
WF_ROWS = 220
SNAP_PX = 10                  # a click this near to a signal means the signal: a channel is only a few pixels wide
SIGNAL_DB = 8.0               # this much above the noise counts as a signal
STEADY_FRAMES = 20            # a signal that never stops for so many frames is no conversation
HINT_S = 8
MODES = ("AM", "FM", "USB", "LSB", "CW")
PASSBAND_HZ = {"AM": 6000, "FM": 9000, "USB": 2700, "LSB": 2700, "CW": 500}


def db_to_index(db: float, bottom: float = -98.0, top: float = -40.0, contrast: float = 1.0) -> int:
    x = (db - bottom) / (top - bottom)
    x = max(0.0, min(1.0, x))
    if contrast != 1.0:
        x = x ** contrast
    return int(x * 255)


def db_ticks(top: float, bottom: float) -> list[int]:
    """Grid lines every 10 or 20 dB inside the range."""
    step = 10 if top - bottom <= 70 else 20
    first = int(top // step) * step
    return [d for d in range(first, int(bottom) - 1, -step) if bottom <= d <= top]


def signal_at(frames, hz: float, width_hz: float = 8000.0) -> str:
    """What the newest frame shows at a frequency: "noise", "signal", or "steady" when it was there in
    practically every frame seen (a carrier or interference of the receiver itself, not someone talking).
    Below 30 MHz, on FM radio and in the air band broadcasts and weather loops never stop either: no "steady"."""
    def heard(f: SpectrumFrame) -> bool:
        per = (f.stop_hz - f.start_hz) / (len(f.bins) - 1)
        i, r = round((hz - f.start_hz) / per), max(1, round(width_hz / 2 / per))
        near = f.bins[max(0, i - r):i + r + 1]
        return bool(near) and max(near) >= sorted(f.bins)[len(f.bins) // 2] + SIGNAL_DB
    frames = [f for f in frames if len(f.bins) > 1]
    if not frames or not heard(frames[-1]):
        return "noise"
    talk_only = hz >= 30e6 and not 87.5e6 <= hz <= 137e6
    return "steady" if talk_only and len(frames) >= STEADY_FRAMES and sum(map(heard, frames)) >= .95 * len(frames) else "signal"


def format_mhz(hz: float, decimals: int = 3) -> str:
    return f"{hz / 1e6:.{decimals}f} MHz"



def receiver_kind_name(src: SpectrumSource) -> str:
    """Display name of the receiver software feeding a real spectrum."""
    return {"openwebrx": "OpenWebRX", "websdr": "WebSDR", "usb": _("My antenna")}.get(src.receiver_kind, "KiwiSDR")

class SpectrumCanvas(Gtk.DrawingArea):
    def __init__(self, palette: Palette, on_tune: Callable[[float], None] | None = None) -> None:
        super().__init__()
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_accessible_role(Gtk.AccessibleRole.IMG)
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Radio spectrum and waterfall"])
        self.palette = palette
        self.view = "spectrum"          # or "waterfall"
        self.mode = "FM"
        self.source = SpectrumSource()
        self.real_range = (-30.0, -125.0)   # (top, bottom) dBm for real data; user adjustable
        self.contrast = 1.0
        self.frame: SpectrumFrame | None = None
        self.frames_received = 0
        self._on_tune = on_tune
        self.on_tuned: Callable[[float, str], None] = lambda _hz, _what: None     # set by the panel
        self._recent: deque[SpectrumFrame] = deque(maxlen=60)
        self._hover_x: float | None = None
        self.hint: tuple[str, ...] = ()         # what the last click found, over the plot for a few seconds
        self._rows: deque[bytes] = deque(maxlen=WF_ROWS)
        self._wf_buf: bytearray | None = None      # RGB24 pixels of the ring buffer
        self._wf_head = 0
        self._wf_width = 0
        self._lut: list[bytes] = []
        self._build_lut()
        self.set_draw_func(self._draw)
        click = Gtk.GestureClick(button=Gdk.BUTTON_PRIMARY)
        click.connect("pressed", self._on_click)
        self.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda _c, x, _y: self._hover(x))
        motion.connect("leave", lambda _c: self._hover(None))
        self.add_controller(motion)
        self.set_cursor_from_name("crosshair")
        self._update_tooltip()

    # ------------------------------------------------------------------ data
    def _build_lut(self) -> None:
        p = self.palette
        ramp = colormap([p[f"wf{i}"] for i in range(6)])
        self._lut = [bytes((int(b * 255), int(g * 255), int(r * 255), 255)) for r, g, b in ramp]  # BGRA

    def set_palette(self, palette: Palette) -> None:
        self.palette = palette
        self._build_lut()
        self._rebuild_waterfall()
        self.queue_draw()

    # ------------------------------------------------------------------ source and range
    @property
    def db_range(self) -> tuple[float, float]:
        """(top, bottom) of the vertical scale for the current data."""
        if self.frame is not None and not self.frame.synthetic:
            return self.real_range
        return DB_TOP, DB_BOTTOM

    def set_source(self, src: SpectrumSource) -> None:
        if src.kind != self.source.kind:
            self.clear()                # never mix demo rows with received ones in the waterfall
        self.source = src
        self._update_tooltip()
        self.queue_draw()

    def set_range(self, top: float, bottom: float, contrast: float) -> None:
        self.real_range, self.contrast = (top, bottom), contrast
        self._rows.clear()              # old rows were coloured with the old range
        self._rebuild_waterfall()
        self.queue_draw()

    def clear(self) -> None:
        self.frame = None
        self._recent.clear()
        self._rows.clear()
        self._rebuild_waterfall()

    def _update_tooltip(self) -> None:
        if self.source.kind == "real":
            tip = None                  # the label at the pointer says it; a tooltip covered the signals
        elif self.source.kind == "off":
            tip = _("The analyser is switched off.")
        else:
            tip = _("Synthetic demo data — not real SDR reception. Click to move the marker.")
        self.set_tooltip_text(tip)

    def _index(self, frame: SpectrumFrame):
        if frame.synthetic:
            return lambda v: db_to_index(v)
        top, bottom = self.real_range
        return lambda v: db_to_index(v, bottom, top, self.contrast)

    def push(self, frame: SpectrumFrame) -> None:
        if self.source.kind == "off":
            return
        old = self.frame
        if old is not None and (old.synthetic != frame.synthetic or abs(old.start_hz - frame.start_hz) > 1
                                or abs(old.stop_hz - frame.stop_hz) > 1):
            self._rows.clear()          # new band / span / source: history of another range is meaningless
            self._recent.clear()
            self._rebuild_waterfall()
        self.frame = frame
        self._recent.append(frame)
        self.frames_received += 1
        idx = self._index(frame)
        row = bytes(idx(v) for v in frame.bins)
        self._rows.append(row)
        self._write_row(row)
        self.queue_draw()

    def _ensure_surface(self, width: int) -> None:
        if self._wf_buf is None or self._wf_width != width:
            # rows of another width cannot be drawn on this surface; keeping them made the rebuild resize
            # the surface back and forth for ever (RecursionError seen on a real receiver, 2026-12-20)
            kept = [r for r in self._rows if len(r) == width]
            if len(kept) != len(self._rows):
                self._rows.clear()
                self._rows.extend(kept)
            self._wf_width = width
            self._wf_stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_RGB24, width)
            self._wf_buf = bytearray(self._wf_stride * WF_ROWS)
            self._rebuild_waterfall()

    def _rebuild_waterfall(self) -> None:
        if self._wf_buf is None:
            return
        r, g, b = self.palette["wf0"]
        self._wf_buf[:] = bytes((int(b * 255), int(g * 255), int(r * 255), 255)) * (len(self._wf_buf) // 4)
        self._wf_head = 0
        for row in list(self._rows):
            if len(row) == self._wf_width:
                self._write_row(row, rebuild=True)

    def _write_row(self, row: bytes, rebuild: bool = False) -> None:
        if self._wf_buf is None or len(row) != self._wf_width:
            self._ensure_surface(len(row))
            if not rebuild:
                return            # the rebuild already wrote every stored row, including this one
        assert self._wf_buf is not None
        lut = self._lut
        off = self._wf_head * self._wf_stride
        self._wf_buf[off:off + len(row) * 4] = b"".join(lut[i] for i in row)
        self._wf_head = (self._wf_head + 1) % WF_ROWS

    # ------------------------------------------------------------------ input
    def _plot_x(self, w: float) -> tuple[float, float]:
        left = 58.0
        return left, max(10.0, w - left - 14)

    def _on_click(self, _g: Gtk.GestureClick, _n: int, x: float, _y: float) -> None:
        hz = self.hz_at(x)
        if hz is None or not self._on_tune:
            return
        assert self.frame is not None
        what = "" if self.frame.synthetic else signal_at(self._recent, hz)
        self.frame = replace(self.frame, marker_hz=hz)       # the marker moves now, not with the next frame
        self.queue_draw()
        self._on_tune(hz)
        self.on_tuned(hz, what)

    def hz_at(self, x: float) -> float | None:
        """The frequency a click at x means: the strongest signal within SNAP_PX, else the spot itself."""
        f = self.frame
        if f is None or len(f.bins) < 2:
            return None
        left, pw = self._plot_x(self.get_width())
        t = (x - left) / pw
        if not 0 <= t <= 1:
            return None
        if not f.synthetic:
            n = len(f.bins) - 1
            lo, hi = max(0, round((t - SNAP_PX / pw) * n)), min(n, round((t + SNAP_PX / pw) * n))
            best = max(range(lo, hi + 1), key=lambda i: f.bins[i])
            if f.bins[best] >= sorted(f.bins)[len(f.bins) // 2] + SIGNAL_DB:
                t = best / n
        return round((f.start_hz + t * (f.stop_hz - f.start_hz)) / 500) * 500

    def _hover(self, x: float | None) -> None:
        self._hover_x = x
        self.queue_draw()

    def set_hint(self, *parts: str) -> None:
        self.hint = parts
        self.queue_draw()

    def _draw_hint(self, cr: cairo.Context, w: float, h: float) -> None:
        """Drawn, not a label on top: GTK sometimes never gave such a label a size, so it stayed unseen."""
        if not self.hint:
            return
        p = self.palette
        lines = [" ".join(self.hint)]
        cr.select_font_face("Ubuntu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(13)
        if cr.text_extents(lines[0]).x_advance > w - 50:
            lines = list(self.hint)
        bw = max(cr.text_extents(t).x_advance for t in lines) + 26
        bh = 18 * len(lines) + 10
        x, y = (w - bw) / 2, h - bh - 8
        rounded_rect(cr, x, y, bw, bh, 8)
        cr.set_source_rgba(*p.rgba("panel2", .95))
        cr.fill_preserve()
        cr.set_source_rgba(*p.rgba("amber", .7))
        cr.set_line_width(1)
        cr.stroke()
        for i, t in enumerate(lines):
            text(cr, t, w / 2, y + 18 + 18 * i, 13, p.rgba("text"), bold=True, align="center")

    def _draw_hover(self, cr: cairo.Context, left: float, pw: float, h: float) -> None:
        """At the pointer: where a click would tune to."""
        hz = self.hz_at(self._hover_x) if self._hover_x is not None else None
        if hz is None or self.frame is None or self.source.kind != "real":
            return
        p = self.palette
        x = self._marker_x(self.frame, left, pw, hz)
        cr.save()
        cr.set_dash([4, 3])
        cr.set_line_width(1)
        cr.set_source_rgba(*p.rgba("amber", .9))
        cr.move_to(round(x) + .5, 24)
        cr.line_to(round(x) + .5, h)
        cr.stroke()
        cr.restore()
        lw = 150
        bx = min(max(left, x - lw / 2), left + pw - lw)
        rounded_rect(cr, bx, 2, lw, 22, 4)
        cr.set_source_rgba(*p.rgba("panel2", .95))
        cr.fill_preserve()
        cr.set_source_rgba(*p.rgba("amber", .8))
        cr.set_line_width(1)
        cr.stroke()
        text(cr, _("Click: {mhz}").format(mhz=format_mhz(hz)), bx + lw / 2, 18, 12.5, p.rgba("text"), bold=True,
             align="center")

    # ------------------------------------------------------------------ drawing
    def _draw(self, _a: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        p = self.palette
        rounded_rect(cr, 0, 0, w, h, 8)
        cr.clip()
        cr.set_source_rgb(*p["spec_bg"])
        cr.paint()
        left, pw = self._plot_x(w)
        f = self.frame
        if self.view == "spectrum":
            low = h < 130
            spec_h = h - 10.0 if low else max(80.0, h * 0.46)       # a low strip: only the spectrum, no sliver of waterfall
            self._draw_spectrum(cr, left, 18, pw, spec_h - 40, f)
            self._draw_freq_axis(cr, left, spec_h - 4, pw, f)
            if not low:
                self._draw_waterfall(cr, 0, spec_h + 6, w, h - spec_h - 6, f, left, pw)
        else:
            self._draw_freq_axis(cr, left, 18, pw, f)
            self._draw_waterfall(cr, 0, 28, w, h - 28, f, left, pw)
        self._draw_hover(cr, left, pw, h)
        mark_y = 14 if self.view == "spectrum" else h - 8
        if self.source.kind == "off":
            text(cr, _("Analyser off"), w / 2, h / 2, 13, p.rgba("text_dim"), align="center")
        elif f is None:
            text(cr, _("Waiting for spectrum data…"), w / 2, h / 2, 13, p.rgba("text_dim"), align="center")
        elif f.synthetic:
            text(cr, _("SYNTHETIC · NOT RECEIVED"), left + pw - 4, mark_y, 10,
                 p.rgba("amber", .85), bold=True, align="right")
        else:
            text(cr, _("REAL · {rx}").format(rx=self.source.receiver or receiver_kind_name(self.source))[:60], left + pw - 4, mark_y, 10,
                 p.rgba("green", .9), bold=True, align="right")
        self._draw_hint(cr, w, h)

    @staticmethod
    def _peaks(f: SpectrumFrame, top: float, bottom: float, count: int = 3) -> list[int]:
        """Indices of the strongest local maxima clearly above the noise floor, at least 1/12 span apart."""
        bins = f.bins
        n = len(bins)
        if n < 8:
            return []
        floor = sorted(bins)[n // 2]
        cand = sorted((i for i in range(1, n - 1) if bins[i] >= bins[i - 1] and bins[i] >= bins[i + 1]
                       and bins[i] > floor + 15), key=lambda i: bins[i], reverse=True)
        out: list[int] = []
        for i in cand:
            if all(abs(i - j) > n // 12 for j in out):
                out.append(i)
            if len(out) == count:
                break
        return out

    def _marker_x(self, f: SpectrumFrame, left: float, pw: float, hz: float | None = None) -> float:
        hz = f.marker_hz if hz is None else hz
        return left + (hz - f.start_hz) / (f.stop_hz - f.start_hz) * pw

    def _draw_spectrum(self, cr: cairo.Context, x0: float, y0: float, pw: float, ph: float,
                       f: SpectrumFrame | None) -> None:
        p = self.palette
        top, bottom = self.db_range
        real = f is not None and not f.synthetic
        cr.set_line_width(1)
        ticks = db_ticks(top, bottom) if real else [-30, -45, -60, -75, -90]
        for db in ticks:
            y = y0 + (top - db) / (top - bottom) * ph
            cr.set_source_rgba(*p.rgba("spec_grid", 1))
            cr.move_to(x0, round(y) + .5)
            cr.line_to(x0 + pw, round(y) + .5)
            cr.stroke()
            if real or db % 30 == 0:
                text(cr, f"{db} {self.source.unit}" if real and db == ticks[0] else f"{db} dB" if not real
                     else f"{db}", x0 - 8, y + 4, 12, p.rgba("text_dim"), align="right")
        for i in range(1, 12):
            x = x0 + pw * i / 12
            cr.move_to(round(x) + .5, y0)
            cr.line_to(round(x) + .5, y0 + ph)
        cr.set_source_rgba(*p.rgba("spec_grid", .7))
        cr.stroke()
        if f is None:
            return
        # passband
        bw = PASSBAND_HZ.get(self.mode, 3000)
        lo = f.marker_hz - (0 if self.mode == "USB" else bw if self.mode == "LSB" else bw / 2)
        hi = lo + bw
        xa, xb = self._marker_x(f, x0, pw, lo), self._marker_x(f, x0, pw, hi)
        cr.rectangle(xa, y0, max(2, xb - xa), ph)
        cr.set_source_rgba(*p.rgba("amber", .16))
        cr.fill()

        n = len(f.bins)

        def pt(i: int, v: float) -> tuple[float, float]:
            yv = (top - max(bottom, min(top, v))) / (top - bottom)
            return x0 + pw * i / (n - 1), y0 + yv * ph

        cr.move_to(x0, y0 + ph)
        for i, v in enumerate(f.bins):
            cr.line_to(*pt(i, v))
        cr.line_to(x0 + pw, y0 + ph)
        cr.close_path()
        g = cairo.LinearGradient(0, y0, 0, y0 + ph)
        g.add_color_stop_rgba(0, *p["spec_trace"], .75)
        g.add_color_stop_rgba(1, *p["spec_fill"], .08 if p.dark else .15)
        cr.set_source(g)
        cr.fill()
        cr.move_to(*pt(0, f.bins[0]))
        for i, v in enumerate(f.bins):
            cr.line_to(*pt(i, v))
        cr.set_source_rgb(*p["spec_trace"])
        cr.set_line_width(1.2)
        cr.stroke()
        if real:      # strongest peaks with their frequency (at most 3, well apart)
            for i in self._peaks(f, top, bottom):
                px, py = pt(i, f.bins[i])
                cr.arc(px, py, 2.6, 0, 6.2832)
                cr.set_source_rgba(*p.rgba("amber", .95))
                cr.fill()
                hz = f.start_hz + (f.stop_hz - f.start_hz) * i / (n - 1)
                text(cr, f"{hz / 1e3:.1f}", px, max(y0 + 10, py - 6), 10, p.rgba("amber", .95), align="center")

        mx = self._marker_x(f, x0, pw)
        cr.set_source_rgba(*p.rgba("text", .85))
        cr.set_line_width(1)
        cr.move_to(round(mx) + .5, y0 + 2)
        cr.line_to(round(mx) + .5, y0 + ph)
        cr.stroke()
        label = format_mhz(f.marker_hz)
        lw = 86
        bx = min(max(x0, mx - lw / 2), x0 + pw - lw)
        rounded_rect(cr, bx, y0 - 16, lw, 22, 4)
        cr.set_source_rgba(*p.rgba("panel2", .95))
        cr.fill_preserve()
        cr.set_source_rgba(*p.rgba("text_dim", .8))
        cr.stroke()
        text(cr, label, bx + lw / 2, y0, 13, p.rgba("text"), bold=True, align="center")

    def _draw_freq_axis(self, cr: cairo.Context, x0: float, y: float, pw: float, f: SpectrumFrame | None) -> None:
        if f is None:
            return
        p = self.palette
        span = f.stop_hz - f.start_hz
        ticks = 3 if pw > 500 else 2
        for i in range(ticks + 1):
            hz = f.start_hz + span * i / ticks
            x = x0 + pw * i / ticks
            align = "left" if i == 0 else "right" if i == ticks else "center"
            text(cr, format_mhz(hz), x, y + 10, 12.5, p.rgba("text"), align=align)

    def _draw_waterfall(self, cr: cairo.Context, x: float, y: float, w: float, h: float,
                        f: SpectrumFrame | None, left: float, pw: float) -> None:
        if h <= 4:
            return
        cr.save()
        cr.rectangle(x, y, w, h)
        cr.clip()
        cr.set_source_rgb(*self.palette["wf0"])
        cr.paint()
        if self._wf_buf is not None and self._rows:
            # Linearise the ring (oldest -> newest) into a fresh buffer: GTK may keep the previous surface
            # in its render tree, and a single paint avoids a filtering seam between the two ring halves.
            cut = self._wf_head * self._wf_stride
            linear = bytearray(self._wf_buf[cut:]) + self._wf_buf[:cut]
            surf = cairo.ImageSurface.create_for_data(linear, cairo.FORMAT_RGB24, self._wf_width, WF_ROWS,
                                                      self._wf_stride)
            cr.save()
            cr.translate(left, y + h)              # columns line up with the spectrum trace above
            cr.scale(pw / self._wf_width, -h / WF_ROWS)  # newest row (last) at the top
            cr.set_source_surface(surf, 0, 0)
            pat = cr.get_source()
            pat.set_filter(cairo.FILTER_BILINEAR)
            pat.set_extend(cairo.EXTEND_PAD)
            cr.rectangle(0, 0, self._wf_width, WF_ROWS)
            cr.fill()
            cr.restore()
        if f is not None:
            mx = self._marker_x(f, left, pw)
            cr.set_source_rgba(1, 1, 1, .5) if self.palette.dark else cr.set_source_rgba(0, 0, 0, .45)
            cr.set_line_width(1)
            cr.move_to(round(mx) + .5, y)
            cr.line_to(round(mx) + .5, y + h)
            cr.stroke()
        cr.restore()


class SpectrumPanel(Gtk.Box):
    """Toolbar (SPECTRUM / WATERFALL, demo tag, AM FM USB LSB CW) above the canvas."""

    def __init__(self, palette: Palette, on_tune: Callable[[float], None],
                 on_mode: Callable[[str], None], on_analyzer: Callable[[bool], None] | None = None,
                 on_range: Callable[[float, float, float], None] | None = None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=["lw-panel", "lw-spectrum-frame"])
        self._on_mode = on_mode
        self._on_analyzer = on_analyzer
        self._on_range = on_range
        self._syncing = False
        bar = Gtk.Box(spacing=4, css_classes=["lw-spec-toolbar"])
        self.btn_spectrum = Gtk.ToggleButton(css_classes=["lw-view-tab"], active=True)
        self.btn_spectrum.set_child(self._tab_content("lw-spectrum-symbolic", _("SPECTRUM")))
        self.btn_waterfall = Gtk.ToggleButton(css_classes=["lw-view-tab"], group=self.btn_spectrum)
        self.btn_waterfall.set_child(self._tab_content("lw-waterfall-symbolic", _("WATERFALL")))
        # narrow windows hide these labels (window breakpoint); the icons and tooltips stay
        self.view_labels = [b.get_child().get_last_child() for b in (self.btn_spectrum, self.btn_waterfall)]
        self.btn_spectrum.set_tooltip_text(_("Spectrum"))
        self.btn_waterfall.set_tooltip_text(_("Waterfall"))
        bar.append(self.btn_spectrum)
        bar.append(self.btn_waterfall)
        self.demo_tag = Gtk.Label(label=_("DEMO DATA · SYNTHETIC"), css_classes=["lw-demo-tag"], margin_start=10,
                                  valign=Gtk.Align.CENTER,
                                  tooltip_text=_("Generated signals for the prototype. No receiver is connected."))
        bar.append(self.demo_tag)
        bar.append(Gtk.Box(hexpand=True))
        self.power = Gtk.ToggleButton(icon_name="system-shutdown-symbolic", active=True, valign=Gtk.Align.CENTER,
                                      css_classes=["flat", "lw-analyzer-power"], margin_bottom=4,
                                      tooltip_text=_("Analyser on/off (off: no spectrum connection and no drawing)"))
        self.power.connect("toggled", self._power_toggled)
        bar.append(self.power)
        self.range_btn = Gtk.MenuButton(icon_name="lw-sliders-symbolic", valign=Gtk.Align.CENTER,
                                        css_classes=["flat"], margin_bottom=4, margin_end=6,
                                        tooltip_text=_("dB range and waterfall contrast"))
        self.range_btn.set_popover(self._range_popover())
        bar.append(self.range_btn)
        self.mode_buttons: dict[str, Gtk.ToggleButton] = {}
        first: Gtk.ToggleButton | None = None
        for m in MODES:
            b = Gtk.ToggleButton(label=m, css_classes=["lw-chip"], valign=Gtk.Align.CENTER, margin_bottom=4,
                                 tooltip_text=_("{mode} demodulation").format(mode=m))
            if first is None:
                first = b
            else:
                b.set_group(first)
            b.connect("toggled", self._mode_toggled, m)
            self.mode_buttons[m] = b
            bar.append(b)
        self.size_btn = Gtk.Button(label=_("Enlarge"), css_classes=["lw-chip"], valign=Gtk.Align.CENTER,
                                   margin_bottom=4, margin_end=4, visible=False,
                                   tooltip_text=_("A taller or a lower spectrum"))      # WORLD SDR only
        bar.append(self.size_btn)
        self.append(bar)
        self.canvas = SpectrumCanvas(palette, on_tune)
        frame = Gtk.Box(margin_start=6, margin_end=6, margin_top=6, margin_bottom=6)
        frame.append(self.canvas)
        self.append(frame)
        self._hint_source = 0
        self.canvas.on_tuned = self._tuned
        self.btn_spectrum.connect("toggled", self._view_toggled)
        self.mode_buttons["FM"].set_active(True)

    def _range_popover(self) -> Gtk.Popover:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=10, margin_end=10,
                      margin_top=8, margin_bottom=8)
        box.append(Gtk.Label(label=_("Display range (real data)"), xalign=0, css_classes=["lw-caps"]))

        def scale(label: str, lo: float, hi: float, step: float, digits: int) -> Gtk.Scale:
            row = Gtk.Box(spacing=8)
            row.append(Gtk.Label(label=label, xalign=0, width_chars=12))
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
            sc.set_digits(digits)
            sc.set_draw_value(True)
            sc.set_hexpand(True)
            sc.set_size_request(200, -1)
            sc.connect("value-changed", self._range_changed)
            row.append(sc)
            box.append(row)
            return sc
        self.top_scale = scale(_("Top (dBm)"), -80, 0, 5, 0)
        self.bottom_scale = scale(_("Bottom (dBm)"), -160, -40, 5, 0)
        self.top_label, self.bottom_label = (sc.get_parent().get_first_child()
                                             for sc in (self.top_scale, self.bottom_scale))
        self.contrast_scale = scale(_("Contrast"), 0.4, 2.5, 0.1, 1)
        reset = Gtk.Button(label=_("Default"), halign=Gtk.Align.END, css_classes=["flat"])
        reset.connect("clicked", lambda *_a: self.set_range(-30.0, -125.0, 1.0, notify=True))
        box.append(reset)
        pop = Gtk.Popover(child=box)
        return pop

    def set_range(self, top: float, bottom: float, contrast: float, notify: bool = False) -> None:
        self._syncing = True
        self.top_scale.set_value(top)
        self.bottom_scale.set_value(bottom)
        self.contrast_scale.set_value(contrast)
        self._syncing = False
        self.canvas.set_range(top, bottom, contrast)
        if notify and self._on_range:
            self._on_range(top, bottom, contrast)

    def _range_changed(self, *_a: object) -> None:
        if self._syncing:
            return
        top, bottom = self.top_scale.get_value(), self.bottom_scale.get_value()
        if top - bottom < 20:                 # keep a usable range
            return
        contrast = self.contrast_scale.get_value()
        self.canvas.set_range(top, bottom, contrast)
        if self._on_range:
            self._on_range(top, bottom, contrast)

    def _power_toggled(self, b: Gtk.ToggleButton) -> None:
        if not self._syncing and self._on_analyzer:
            self._on_analyzer(b.get_active())

    def _tuned(self, hz: float, what: str) -> None:
        """Say what a click did: most clicks land in silence, which looked as if nothing had happened."""
        if not what:
            return
        self.canvas.set_hint(_("Tuned to {mhz}.").format(mhz=format_mhz(hz)), {
            "noise": _("Only noise here now: you will hear something when somebody talks."),
            "steady": _("This signal never stops: it is usually interference, not a conversation."),
            "signal": _("There is a signal here now."),
        }[what])
        if self._hint_source:
            GLib.source_remove(self._hint_source)
        self._hint_source = GLib.timeout_add_seconds(HINT_S, self._hide_hint)

    def _hide_hint(self) -> bool:
        self._hint_source = 0
        self.canvas.set_hint()
        return GLib.SOURCE_REMOVE

    def set_source(self, src: SpectrumSource) -> None:
        """Label and canvas follow where the data come from."""
        if src.kind != "real":
            self.canvas.set_hint()
        self.canvas.set_source(src)
        self._syncing = True
        self.power.set_active(src.kind != "off")
        self._syncing = False
        for c in ("live", "off"):
            self.demo_tag.remove_css_class(c)
        calibrated = src.kind != "real" or src.calibrated
        self.top_label.set_label(_("Top (dBm)") if calibrated else _("Top (dB)"))
        self.bottom_label.set_label(_("Bottom (dBm)") if calibrated else _("Bottom (dB)"))
        if src.kind == "real":
            if src.receiver_kind == "openwebrx":
                self.demo_tag.set_label(_("REAL SPECTRUM · OPENWEBRX"))
            elif src.receiver_kind == "usb":
                self.demo_tag.set_label(_("REAL SPECTRUM · MY ANTENNA"))
            else:
                self.demo_tag.set_label(_("REAL SPECTRUM · KIWISDR"))
            self.demo_tag.add_css_class("live")
            tip = (_("Spectrum of what your own USB receiver hears now.") if src.receiver_kind == "usb" else
                   _("Spectrum computed by the receiver {rx} and received live.").format(rx=src.receiver))
            if not calibrated:
                tip += " " + _("Levels are in dB relative to the receiver's full scale, not calibrated dBm.")
            self.demo_tag.set_tooltip_text(tip)
        elif src.kind == "off":
            self.demo_tag.set_label(_("ANALYSER OFF"))
            self.demo_tag.add_css_class("off")
            self.demo_tag.set_tooltip_text(_("Switch the analyser on with the power button."))
        else:
            self.demo_tag.set_label(_("DEMO DATA · SYNTHETIC"))
            self.demo_tag.set_tooltip_text(src.message or _("Generated signals for the prototype. "
                                                            "No receiver is connected."))

    @staticmethod
    def _tab_content(icon: str, label: str) -> Gtk.Widget:
        box = Gtk.Box(spacing=8)
        box.append(Gtk.Image(icon_name=icon))
        box.append(Gtk.Label(label=label))
        return box

    def set_demo_modes_visible(self, visible: bool) -> None:
        """WORLD SDR has the real mode selector in the receiver panel; hide the demo chips there."""
        for b in self.mode_buttons.values():
            b.set_visible(visible)

    def _view_toggled(self, b: Gtk.ToggleButton) -> None:
        self.canvas.view = "spectrum" if b.get_active() else "waterfall"
        self.canvas.queue_draw()

    def _mode_toggled(self, b: Gtk.ToggleButton, mode: str) -> None:
        if b.get_active():
            self.canvas.mode = mode
            self.canvas.queue_draw()
            self._on_mode(mode)

    def set_view(self, view: str) -> None:
        (self.btn_spectrum if view == "spectrum" else self.btn_waterfall).set_active(True)
