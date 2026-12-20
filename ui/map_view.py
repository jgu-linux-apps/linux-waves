"""GLOBAL RADIO MAP: offline vector world map. Live mode: real Mumble voice servers and public KiwiSDR
receivers; demo mode (no network or switched off): demo PTT stations, SDR receivers and illustrative links.

Rendering is split in two layers: the static background (ocean, graticule, land, coastline) is cached in an
image surface and rebuilt only when the view or the theme changes; markers and the selection ring are drawn
on top every frame, so the gentle marker pulse costs almost nothing."""
from __future__ import annotations

import logging
import math
from collections.abc import Callable, Sequence

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gdk, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import LIVE_STATION_ID, Link, Station, StationKind  # noqa: E402

from .draw import glow_dot, rounded_rect, text  # noqa: E402
from .geo import LAT_BOTTOM, LAT_TOP, Viewport, great_circle, load_rings, nearest  # noqa: E402
from .palette import Palette  # noqa: E402
from .resources import MAPS  # noqa: E402

log = logging.getLogger(__name__)


def server_status_text(s: Station) -> str:
    """Last check of a voice server, as honest as the check allows (FRN: only that the port answers)."""
    if s.online is None:
        return _("not checked yet")
    if not s.online:
        return _("not reachable")
    if s.protocol == "frn":
        return _("server reachable (FRN does not report people before login)")
    return _("online")


def server_bubble(s: Station) -> str:
    if not s.address:                                   # demo PTT station
        return _("(1 user)") if s.users == 1 else _("({n} users)").format(n=s.users)
    if s.online is None:
        return _("(status unknown)")
    if not s.online:
        return _("(not reachable)")
    if s.protocol == "frn":
        return _("(FRN • reachable)")
    return _("(1 user)") if s.users == 1 else _("({n} users)").format(n=s.users)


class MapCanvas(Gtk.DrawingArea):
    def __init__(self, palette: Palette, on_select: Callable[[Station | None], None] | None = None) -> None:
        super().__init__()
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_focusable(True)
        self.set_accessible_role(Gtk.AccessibleRole.IMG)
        self.update_property([Gtk.AccessibleProperty.LABEL], [_("World map with demonstration radio stations")])
        self.palette = palette
        self.view = Viewport()
        self.stations: list[Station] = []
        self.links: list[Link] = []
        self.selected: Station | None = None
        self.hovered: Station | None = None
        self.show_links = True
        self.details_open = False      # the panel's popover already shows the selected station
        self._on_select = on_select
        self._land_path: cairo.Path | None = None
        self._bg: cairo.ImageSurface | None = None
        self._bg_key: tuple | None = None
        self._arcs: list[list[tuple[float, float]]] = []
        self._phase = 0.0
        self._drag_origin: tuple[float, float] | None = None
        self._dragged = False
        self._load_land()
        self.set_draw_func(self._draw)

        drag = Gtk.GestureDrag(button=Gdk.BUTTON_PRIMARY)
        drag.connect("drag-begin", self._drag_begin)
        drag.connect("drag-update", self._drag_update)
        drag.connect("drag-end", self._drag_end)
        self.add_controller(drag)
        scroll = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
        scroll.connect("scroll", self._on_scroll)
        self.add_controller(scroll)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_motion)
        motion.connect("leave", self._on_leave)
        self.add_controller(motion)
        self._pointer = (0.0, 0.0)
        pinch = Gtk.GestureZoom()
        pinch.connect("scale-changed", self._on_pinch)
        pinch.connect("begin", lambda g, _s: setattr(self, "_pinch_zoom", self.view.zoom))
        self.add_controller(pinch)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)
        self._tick = self.add_tick_callback(self._on_tick)

    # ------------------------------------------------------------------ data
    def _load_land(self) -> None:
        try:
            rings = load_rings(MAPS / "world.json")
        except (OSError, ValueError) as exc:
            log.error("World map not available: %s", exc)
            return
        surf = cairo.ImageSurface(cairo.FORMAT_A8, 1, 1)
        cr = cairo.Context(surf)
        for flat in rings:
            cr.move_to(flat[0], -flat[1])
            for i in range(2, len(flat), 2):
                cr.line_to(flat[i], -flat[i + 1])
            cr.close_path()
        self._land_path = cr.copy_path()   # lon, -lat; replayed under a view transform

    def set_data(self, stations: Sequence[Station], links: Sequence[Link]) -> None:
        self.stations = list(stations)
        self.links = list(links)
        by_id = {s.id: s for s in self.stations}
        # a selection from the previous data set (e.g. a demo station after the live map loads) must not linger
        self.hovered = by_id.get(self.hovered.id) if self.hovered else None
        if self.selected is not None and self.selected.id not in by_id:
            self.select(None)
        elif self.selected is not None:
            self.selected = by_id[self.selected.id]
        self._arcs = [great_circle(by_id[l.a].lat, by_id[l.a].lon, by_id[l.b].lat, by_id[l.b].lon)
                      for l in self.links if l.a in by_id and l.b in by_id]
        self.queue_draw()

    def set_palette(self, palette: Palette) -> None:
        self.palette = palette
        self._bg_key = None
        self.queue_draw()

    # ------------------------------------------------------------------ public actions
    def zoom_in(self) -> None:
        self.view.zoom_at(1.5, self.view.width / 2, self.view.height / 2)
        self.queue_draw()

    def zoom_out(self) -> None:
        self.view.zoom_at(1 / 1.5, self.view.width / 2, self.view.height / 2)
        self.queue_draw()

    def reset_view(self) -> None:
        self.view.reset()
        self.queue_draw()

    def center_on_selected(self) -> None:
        if self.selected:
            self.view.center_lon, self.view.center_lat = self.selected.lon, self.selected.lat
            if self.view.zoom < 2.5:
                self.view.zoom = 2.5
            self.view.clamp()
            self.queue_draw()

    def select(self, station: Station | None, notify: bool = True) -> None:
        self.selected = station
        self.queue_draw()
        if notify and self._on_select:
            self._on_select(station)

    def station_point(self, station: Station) -> tuple[float, float]:
        return self.view.to_screen(station.lon, station.lat)

    # ------------------------------------------------------------------ input
    def _drag_begin(self, _g: Gtk.GestureDrag, x: float, y: float) -> None:
        self.grab_focus()
        self._drag_origin = (self.view.center_lon, self.view.center_lat)
        self._dragged = False

    def _drag_update(self, _g: Gtk.GestureDrag, dx: float, dy: float) -> None:
        if self._drag_origin is None:
            return
        if abs(dx) + abs(dy) > 4:
            self._dragged = True
        if self._dragged:
            self.view.center_lon, self.view.center_lat = self._drag_origin
            self.view.pan_pixels(dx, dy)
            self.set_cursor_from_name("grabbing")
            self.queue_draw()

    def _drag_end(self, g: Gtk.GestureDrag, dx: float, dy: float) -> None:
        self.set_cursor_from_name(None)
        if not self._dragged:
            ok, sx, sy = g.get_start_point()
            if ok:
                self.select(self.hit(sx, sy))
        self._drag_origin = None

    def hit(self, x: float, y: float) -> Station | None:
        """Voice servers win over the many receivers around them (they are drawn on top too)."""
        ptt = [s for s in self.stations if s.kind is StationKind.PTT]
        for group in (ptt, self.stations):
            sid = nearest([(s.id, *self.station_point(s)) for s in group], x, y, 12)
            if sid is not None:
                return next(s for s in group if s.id == sid)
        return None

    def _on_scroll(self, _c: Gtk.EventControllerScroll, _dx: float, dy: float) -> bool:
        x, y = self._pointer
        self.view.zoom_at(1.25 if dy < 0 else 0.8, x, y)
        self.queue_draw()
        return True

    def _on_pinch(self, _g: Gtk.GestureZoom, scale: float) -> None:
        base = getattr(self, "_pinch_zoom", self.view.zoom)
        self.view.zoom_at((base * scale) / self.view.zoom, self.view.width / 2, self.view.height / 2)
        self.queue_draw()

    def _on_motion(self, _c: Gtk.EventControllerMotion, x: float, y: float) -> None:
        self._pointer = (x, y)
        if self._drag_origin is not None:
            return
        h = self.hit(x, y)
        if h != self.hovered:
            self.hovered = h
            self.set_cursor_from_name("pointer" if h else None)
            self.queue_draw()

    def _on_leave(self, *_a: object) -> None:
        if self.hovered:
            self.hovered = None
            self.queue_draw()

    def _on_key(self, _c: Gtk.EventControllerKey, keyval: int, _code: int, _state: Gdk.ModifierType) -> bool:
        step = 60
        moves = {Gdk.KEY_Left: (step, 0), Gdk.KEY_Right: (-step, 0), Gdk.KEY_Up: (0, step), Gdk.KEY_Down: (0, -step)}
        if keyval in moves:
            self.view.pan_pixels(*moves[keyval])
        elif keyval in (Gdk.KEY_plus, Gdk.KEY_KP_Add, Gdk.KEY_equal):
            self.zoom_in()
        elif keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self.zoom_out()
        elif keyval == Gdk.KEY_Escape and self.selected:
            self.select(None)
        else:
            return False
        self.queue_draw()
        return True

    def _on_tick(self, _w: Gtk.Widget, clock: Gdk.FrameClock) -> bool:
        # ~2 s pulse; redraw at most ~30 fps to keep CPU low
        t = clock.get_frame_time() / 1e6
        if t - getattr(self, "_last_pulse", 0.0) >= 1 / 30:
            self._last_pulse = t
            self._phase = (t % 2.0) / 2.0
            self.queue_draw()
        return GLib.SOURCE_CONTINUE

    # ------------------------------------------------------------------ drawing
    def _view_transform(self, cr: cairo.Context, dx: float = 0.0) -> None:
        v = self.view
        s = v.scale
        # the land path is stored as (lon, -lat): screen y = h/2 + (center_lat - lat) * s, as in Viewport.to_screen
        cr.translate(v.width / 2 - v.center_lon * s + dx * s, v.height / 2 + v.center_lat * s)
        cr.scale(s, s)

    def _background(self, w: int, h: int, scale_factor: int) -> cairo.ImageSurface:
        v = self.view
        key = (w, h, scale_factor, round(v.zoom, 4), round(v.center_lon, 4), round(v.center_lat, 4),
               self.palette.name)
        if self._bg is not None and key == self._bg_key:
            return self._bg
        p = self.palette
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w * scale_factor, h * scale_factor)
        surf.set_device_scale(scale_factor, scale_factor)
        cr = cairo.Context(surf)
        g = cairo.RadialGradient(w * .5, h * .45, 0, w * .5, h * .45, max(w, h) * .75)
        g.add_color_stop_rgb(0, *p["map_ocean2"])
        g.add_color_stop_rgb(1, *p["map_ocean"])
        cr.set_source(g)
        cr.paint()

        # graticule every 30° (15° when zoomed in)
        step = 15 if v.zoom >= 3 else 30
        cr.set_source_rgba(*p.rgba("map_grid", .9))
        cr.set_line_width(1)
        for lon in range(-180, 181, step):
            x, _ = v.to_screen(lon, 0)
            cr.move_to(round(x) + .5, v.to_screen(0, LAT_TOP)[1])
            cr.line_to(round(x) + .5, v.to_screen(0, LAT_BOTTOM)[1])
        for lat in range(-60, 90, step):
            _, y = v.to_screen(0, lat)
            cr.move_to(v.to_screen(-180, 0)[0], round(y) + .5)
            cr.line_to(v.to_screen(180, 0)[0], round(y) + .5)
        cr.stroke()

        if self._land_path is not None:
            cr.save()
            self._view_transform(cr)
            cr.scale(1, 1)
            cr.append_path(self._land_path)
            cr.restore()
            lg = cairo.LinearGradient(0, 0, 0, h)
            lg.add_color_stop_rgb(0, *p["map_land2"])
            lg.add_color_stop_rgb(1, *p["map_land"])
            cr.set_source(lg)
            cr.fill_preserve()
            cr.set_source_rgba(*p.rgba("map_coast", .55 if p.dark else .8))
            cr.set_line_width(0.8 if v.zoom < 2 else 1.1)
            cr.stroke()
        # soft vignette keeps markers readable near the frame
        vg = cairo.RadialGradient(w / 2, h / 2, min(w, h) * .35, w / 2, h / 2, max(w, h) * .75)
        vg.add_color_stop_rgba(0, 0, 0, 0, 0)
        vg.add_color_stop_rgba(1, 0, 0, 0, .35 if p.dark else .06)
        cr.set_source(vg)
        cr.paint()
        self._bg, self._bg_key = surf, key
        return surf

    def _draw(self, _area: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        if w <= 0 or h <= 0:
            return
        v = self.view
        if (v.width, v.height) != (w, h):
            v.width, v.height = w, h
            v.clamp()
        p = self.palette
        rounded_rect(cr, 0, 0, w, h, 10)
        cr.clip()
        cr.set_source_surface(self._background(w, h, self.get_scale_factor()), 0, 0)
        cr.paint()

        if self.show_links:
            cr.set_line_width(1.4)
            cr.set_dash([6, 4], -self._phase * 20)
            cr.set_source_rgba(*p.rgba("map_link", .65 if p.dark else .75))
            for arc in self._arcs:
                for off in (-360, 0, 360):
                    pts = [v.to_screen(lon + off, lat) for lon, lat in arc]
                    if max(x for x, _ in pts) < 0 or min(x for x, _ in pts) > w:
                        continue
                    cr.move_to(*pts[0])
                    for x, y in pts[1:]:
                        cr.line_to(x, y)
                    cr.stroke()
            cr.set_dash([])

        r = 3.2 + min(2.0, (v.zoom - 1) * 0.5)
        # receivers first, voice servers on top: a few servers must not vanish under hundreds of receivers
        for s in sorted(self.stations, key=lambda st: st.kind is StationKind.PTT):
            x, y = self.station_point(s)
            if not (-20 < x < w + 20 and -20 < y < h + 20):
                continue
            if s.kind is StationKind.PTT:
                pulse = 1 + .35 * math.sin(2 * math.pi * (self._phase + (hash(s.id) % 10) / 10))
                glow_dot(cr, x, y, r, p["map_ptt"], halo=3.0 * pulse, strength=.45)
                if s.address:                               # real server: a contrasting ring keeps it visible
                    cr.set_source_rgba(*p.rgba("map_ocean", .95))
                    cr.set_line_width(1.2)
                    cr.arc(x, y, r + .6, 0, 2 * math.pi)
                    cr.stroke()
            elif s.address and s.id != LIVE_STATION_ID:      # real public receiver: small, many of them
                # KiwiSDR: diamond; OpenWebRX (VHF/UHF): square; WebSDR (browser only): hollow diamond
                full = s.users_max > 0 and s.users >= s.users_max
                rr = r * .62
                cr.save()
                cr.translate(x, y)
                if s.protocol != "openwebrx":
                    cr.rotate(math.pi / 4)
                cr.rectangle(-rr, -rr, rr * 2, rr * 2)
                cr.restore()
                cr.set_source_rgba(*p["map_sdr"], .12 if s.protocol == "websdr" else .35 if full else .95)
                cr.fill_preserve()
                cr.set_source_rgba(*p.rgba("map_ocean", .8))
                cr.set_line_width(.8)
                cr.stroke()
            else:
                glow_dot(cr, x, y, r * .2, p["map_sdr"], halo=10, strength=.25)
                cr.save()
                cr.translate(x, y)
                cr.rotate(math.pi / 4)
                cr.rectangle(-r * .95, -r * .95, r * 1.9, r * 1.9)
                cr.restore()
                cr.set_source_rgb(*p["map_sdr"])
                cr.fill_preserve()
                cr.set_source_rgba(*p.rgba("map_ocean", .9))
                cr.set_line_width(1)
                cr.stroke()

        for s, strong in ((self.hovered, False), (self.selected, True)):
            if s is None:
                continue
            x, y = self.station_point(s)
            col = p["map_ptt"] if s.kind is StationKind.PTT else p["map_sdr"]
            cr.set_source_rgba(*col, .95 if strong else .6)
            cr.set_line_width(2 if strong else 1.5)
            cr.arc(x, y, r + 6 + (2 * self._phase if strong else 0), 0, 2 * math.pi)
            cr.stroke()
            if (strong and not self.details_open) or (not strong and s != self.selected):
                self._bubble(cr, s, x, y, w, h)

    def _bubble(self, cr: cairo.Context, s: Station, x: float, y: float, w: int, h: int) -> None:
        p = self.palette
        title = s.name
        if s.kind is StationKind.PTT:
            sub = server_bubble(s)
        else:
            if s.id == LIVE_STATION_ID:
                sub = _("(connected receiver)")
            elif s.address and s.protocol == "openwebrx":
                sub = _("(OpenWebRX, VHF/UHF)")
            elif s.address and s.protocol == "websdr":
                sub = _("(WebSDR, opens in the browser)")
            elif s.address:
                sub = _("(listeners {n}/{m})").format(n=s.users, m=s.users_max)
            else:
                sub = _("(SDR receiver)")
        cr.select_font_face("Ubuntu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(14)
        tw = cr.text_extents(title).x_advance
        cr.set_font_size(12)
        sw = cr.text_extents(sub).x_advance
        bw, bh = max(tw, sw) + 20, 44
        bx = min(max(6, x + 14), w - bw - 6)
        by = min(max(6, y - bh - 10), h - bh - 6)
        rounded_rect(cr, bx, by, bw, bh, 7)
        cr.set_source_rgba(*p.rgba("panel2", .92))
        cr.fill_preserve()
        cr.set_source_rgba(*p.rgba("border_hi", 1))
        cr.set_line_width(1)
        cr.stroke()
        text(cr, title, bx + bw / 2, by + 19, 14, p.rgba("text"), bold=True, align="center")
        text(cr, sub, bx + bw / 2, by + 36, 12, p.rgba("text_dim"), align="center")


class MapPanel(Gtk.Overlay):
    """Map canvas with zoom buttons, legend, a DEMO badge and a details popover."""

    def __init__(self, palette: Palette, on_select: Callable[[Station | None], None] | None = None,
                 on_connect: Callable[[Station], None] | None = None,
                 on_show_receivers: Callable[[], None] | None = None) -> None:
        super().__init__()
        self._on_connect = on_connect
        self.add_css_class("lw-map-frame")
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self._external_select = on_select
        self.canvas = MapCanvas(palette, self._selected)
        self.set_child(self.canvas)

        zoom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["lw-overlay-buttons"],
                       halign=Gtk.Align.START, valign=Gtk.Align.END, margin_start=12, margin_bottom=12)
        for icon, tip, cb in (("list-add-symbolic", _("Zoom in"), self.canvas.zoom_in),
                              ("list-remove-symbolic", _("Zoom out"), self.canvas.zoom_out)):
            b = Gtk.Button(icon_name=icon, tooltip_text=tip)
            b.connect("clicked", lambda _b, f=cb: f())
            zoom.append(b)
        self.add_overlay(zoom)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["lw-overlay-buttons"],
                        halign=Gtk.Align.END, valign=Gtk.Align.END, margin_end=12, margin_bottom=12)
        for icon, tip, cb in (("lw-globe-symbolic", _("Show the whole world"), self.canvas.reset_view),
                              ("find-location-symbolic", _("Centre on the selected station"),
                               self.canvas.center_on_selected)):
            b = Gtk.Button(icon_name=icon, tooltip_text=tip)
            b.connect("clicked", lambda _b, f=cb: f())
            right.append(b)
        self.receivers_btn = Gtk.Button(icon_name="lw-tower-symbolic",
                                        tooltip_text=_("Show public web receivers (downloads the lists)"))
        if on_show_receivers is not None:
            self.receivers_btn.connect("clicked", lambda _b: on_show_receivers())
        else:
            self.receivers_btn.set_visible(False)
        right.prepend(self.receivers_btn)
        self.add_overlay(right)

        self.add_overlay(self._legend())
        self.badge = Gtk.Label(label=_("DEMO DATA"), css_classes=["lw-demo-tag"], halign=Gtk.Align.END,
                               valign=Gtk.Align.START, margin_top=10, margin_end=12, margin_bottom=12,
                               tooltip_text=_("Stations, positions and links are examples. No network is used."))
        self.add_overlay(self.badge)

        self.popover = Gtk.Popover(css_classes=["lw-station-pop"], autohide=True, has_arrow=True)
        self.popover.set_parent(self.canvas)
        self.popover.set_position(Gtk.PositionType.TOP)
        self._pop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin_top=8, margin_bottom=8,
                                margin_start=10, margin_end=10)
        self.popover.set_child(self._pop_box)
        self.popover.connect("closed", self._popover_closed)
        self.connect("unrealize", lambda *_: self.popover.unparent() if self.popover.get_parent() else None)

    def set_live(self, servers: int, receivers: int) -> None:
        """Live map: real voice servers and KiwiSDR receivers, no demo stations or links."""
        self._live = True
        self.badge.set_label(_("LIVE • {s} VOICE SERVERS • {n} SDR RECEIVERS").format(s=servers, n=receivers))
        self.badge.add_css_class("live")
        self.badge.set_tooltip_text(_("Green: voice servers, Mumble or FRN (approximate position; people online "
                                      "now for Mumble). Amber: public web receivers (diamond KiwiSDR, square OpenWebRX, hollow WebSDR). "
                                      "Click one to connect."))
        self.canvas.update_property([Gtk.AccessibleProperty.LABEL],
                                    [_("World map with real voice servers and web SDR receivers")])
        self._legend_labels["ptt"].set_label(_("Voice server (talk)"))
        self._legend_labels["sdr"].set_label(_("Web SDR receiver (listen)"))
        self._legend_rows["link"].set_visible(False)
        self.receivers_btn.set_tooltip_text(_("Refresh: people on the voice servers and the receiver list"))

    def set_real_receivers(self, count: int) -> None:
        """Badge: PTT is demo, SDR receivers are real once the public list is shown."""
        if getattr(self, "_live", False):
            return
        if count:
            self.badge.set_label(_("PTT: DEMO • {n} REAL SDR RECEIVERS").format(n=count))
            self.badge.set_tooltip_text(_("PTT stations and links are examples. Amber markers are real public "
                                          "web receivers (KiwiSDR, OpenWebRX, WebSDR); click one to connect."))
        else:
            self.badge.set_label(_("DEMO DATA"))
            self.badge.set_tooltip_text(_("Stations, positions and links are examples. No network is used."))

    def _legend(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, css_classes=["lw-legend"],
                      halign=Gtk.Align.START, valign=Gtk.Align.START, margin_top=10, margin_start=12)
        box.append(Gtk.Label(label=_("GLOBAL RADIO MAP"), xalign=0, css_classes=["lw-legend-title"]))
        self._legend_labels: dict[str, Gtk.Label] = {}
        self._legend_rows: dict[str, Gtk.Box] = {}
        for kind, label in (("ptt", _("PTT station")), ("sdr", _("SDR receiver")),
                            ("link", _("Demo link (illustrative)"))):
            row = Gtk.Box(spacing=7)
            swatch = Gtk.DrawingArea(content_width=16, content_height=12)
            swatch.set_draw_func(self._swatch, kind)
            row.append(swatch)
            lbl = Gtk.Label(label=label, xalign=0)
            row.append(lbl)
            box.append(row)
            self._legend_labels[kind], self._legend_rows[kind] = lbl, row
        return box

    def _swatch(self, _a: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int, kind: str) -> None:
        p = self.canvas.palette
        if kind == "ptt":
            glow_dot(cr, w / 2, h / 2, 3.2, p["map_ptt"], halo=2.2)
        elif kind == "sdr":
            cr.translate(w / 2, h / 2)
            cr.rotate(math.pi / 4)
            cr.rectangle(-3.2, -3.2, 6.4, 6.4)
            cr.set_source_rgb(*p["map_sdr"])
            cr.fill()
        else:
            cr.set_source_rgb(*p["map_link"])
            cr.set_line_width(1.5)
            cr.set_dash([4, 3])
            cr.move_to(1, h / 2)
            cr.line_to(w - 1, h / 2)
            cr.stroke()

    def set_palette(self, palette: Palette) -> None:
        self.canvas.set_palette(palette)
        self.queue_draw()
        for child in _walk(self):
            if isinstance(child, Gtk.DrawingArea):
                child.queue_draw()

    def _selected(self, station: Station | None) -> None:
        if station is None:
            self.popover.popdown()
        else:
            self._show_details(station)
        if self._external_select:
            self._external_select(station)

    def _popover_closed(self, *_a: object) -> None:
        self.canvas.details_open = False
        self.canvas.queue_draw()

    def _show_details(self, s: Station) -> None:
        while (child := self._pop_box.get_first_child()) is not None:
            self._pop_box.remove(child)
        if s.kind is StationKind.PTT:
            kind = _("PTT STATION")
            if s.address:
                kind = _("VOICE SERVER") + (f" · {s.protocol.upper()}" if s.protocol else "")
        else:
            kind = _("SDR RECEIVER")
        self._pop_box.append(Gtk.Label(label=kind, xalign=0, css_classes=["lw-pop-kind", s.kind.value]))
        self._pop_box.append(Gtk.Label(label=s.name, xalign=0, css_classes=["lw-pop-title"]))
        rows = [(_("Location"), f"{s.city}, {s.country}" if s.country else s.city),
                (_("Coordinates"), f"{s.lat:.2f}°, {s.lon:.2f}°")]
        real = bool(s.address) and s.id != LIVE_STATION_ID
        server = real and s.kind is StationKind.PTT
        if server:
            rows[0] = (_("Location"), _("{place} (approximate)").format(place=rows[0][1]))
            rows.append((_("Status"), server_status_text(s)))
            if s.online and s.users_max:
                rows.append((_("Online now"), f"{s.users}/{s.users_max}"))
        elif s.kind is StationKind.PTT:
            rows.append((_("Users"), str(s.users)))
        elif real and s.users_max:
            rows.append((_("Listeners"), f"{s.users}/{s.users_max}"))
        if s.detail:
            rows.append((_("About") if server else _("Antenna") if real else _("Info"), s.detail))
        if real:
            rows.append((_("Address"), s.address))
        grid = Gtk.Grid(column_spacing=12, row_spacing=2)
        for i, (k, val) in enumerate(rows):
            grid.attach(Gtk.Label(label=k, xalign=0, css_classes=["lw-label-dim"]), 0, i, 1, 1)
            grid.attach(Gtk.Label(label=val, xalign=0, selectable=True), 1, i, 1, 1)
        self._pop_box.append(grid)
        if server:
            self._pop_box.append(Gtk.Label(label=_("Mumble voice server — real people, run by its owner."),
                                           xalign=0, css_classes=["lw-note"], margin_top=4))
            btn = Gtk.Button(label=_("Connect and talk"), css_classes=["lw-connect-btn"], margin_top=6)
            btn.connect("clicked", lambda _b, st=s: self._connect(st))
            self._pop_box.append(btn)
        elif real:
            note = {"openwebrx": _("Public OpenWebRX receiver (often VHF/UHF) — real, run by its owner. Its "
                                   "tuner is shared by all listeners."),
                    "websdr": _("Public WebSDR receiver — real, run by its owner. It works only in a web browser.")
                    }.get(s.protocol, _("Public KiwiSDR receiver — real, run by its owner."))
            self._pop_box.append(Gtk.Label(label=note, xalign=0, css_classes=["lw-note"], margin_top=4, wrap=True,
                                           max_width_chars=48))
            full = s.users_max > 0 and s.users >= s.users_max
            label = (_("Open in browser") if s.protocol == "websdr" else
                     _("All places taken") if full else _("Connect and listen"))
            btn = Gtk.Button(label=label, css_classes=["lw-connect-btn"], sensitive=not full, margin_top=6)
            btn.connect("clicked", lambda _b, st=s: self._connect(st))
            self._pop_box.append(btn)
        elif s.id != LIVE_STATION_ID:
            self._pop_box.append(Gtk.Label(label=_("Demo station — example position, not a live connection."),
                                           xalign=0, css_classes=["lw-note"], margin_top=4))
        x, y = self.canvas.station_point(s)
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = int(x) - 6, int(y) - 6, 12, 12
        self.popover.set_pointing_to(rect)
        self.canvas.details_open = True
        self.popover.popup()

    def _connect(self, station: Station) -> None:
        self.popover.popdown()
        if self._on_connect is not None:
            self._on_connect(station)


def _walk(widget: Gtk.Widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        yield from _walk(child)
        child = child.get_next_sibling()
