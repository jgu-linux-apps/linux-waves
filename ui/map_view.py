"""GLOBAL RADIO MAP: offline vector world map. Live mode: real Mumble voice servers and public KiwiSDR
receivers; demo mode (no network or switched off): demo PTT stations, SDR receivers and illustrative links.

Rendering is split in two layers: the static background (ocean, graticule, land, coastline) is cached in an
image surface and rebuilt only when the view or the theme changes; markers and the selection ring are drawn
on top every frame, so the gentle marker pulse costs almost nothing."""
from __future__ import annotations

import logging
import math
import unicodedata
from collections.abc import Callable, Sequence

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gdk, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import LIVE_STATION_ID, Link, Station, StationKind  # noqa: E402

from .draw import glow_dot, rounded_rect, text  # noqa: E402
from .geo import LAT_BOTTOM, LAT_TOP, Viewport, cluster, great_circle, load_rings, nearest  # noqa: E402
from .map_places import CITIES, visible_rank  # noqa: E402
from .palette import Palette  # noqa: E402
from .resources import MAPS  # noqa: E402

log = logging.getLogger(__name__)
CELL_PX = 58               # receivers closer than about this are drawn as one numbered group
AREA_DEG = 9.0             # "My area": about 600 km across at Polish latitudes
DETAILS_PX = 130           # room the details card takes at the bottom
GROUP_ROWS = 8             # receivers listed for a group that cannot be split by zooming
LABEL_SCALE = 55.0         # pixels per degree from which single receivers carry their name


def map_name(name: str) -> str:
    """A receiver's name for a map label: owners decorate names with symbols the map font does not have."""
    clean = "".join(c if unicodedata.category(c)[0] in "LNPZ" or c == "+" else " " for c in name)
    return " ".join(clean.split()).strip(" -|,.•/") or name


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
    def __init__(self, palette: Palette, on_select: Callable[[Station | None], None] | None = None,
                 on_group: Callable[[list[Station]], None] | None = None) -> None:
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
        self._on_group = on_group
        self.playing: set[str] = set()       # addresses that play now (receiver or voice server)
        self._groups: list[tuple[float, float, list[Station]]] = []        # lon, lat, receivers (one or many)
        self._groups_key: tuple | None = None
        self._data_no = 0
        self._show_later: tuple[float, float, float] | None = None         # asked before the widget had a size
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
        # the outline is stored in 0.1 degree steps, which show as stairs when zoomed in: round the corners there
        cr.new_path()
        for flat in rings:
            pts = [(flat[i], -flat[i + 1]) for i in range(0, len(flat), 2)]
            if len(pts) < 3:
                continue
            mids = [((ax + bx) / 2, (ay + by) / 2) for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1])]
            x0, y0 = mids[-1]
            cr.move_to(x0, y0)
            for (px, py), (x, y) in zip(pts, mids):
                cr.curve_to(x0 + (px - x0) * 2 / 3, y0 + (py - y0) * 2 / 3, x + (px - x) * 2 / 3, y + (py - y) * 2 / 3, x, y)
                x0, y0 = x, y
            cr.close_path()
        self._land_smooth = cr.copy_path()

    def set_data(self, stations: Sequence[Station], links: Sequence[Link]) -> None:
        self.stations = list(stations)
        self.links = list(links)
        self._data_no += 1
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
        self._show_later = None
        self.view.reset()
        self.queue_draw()

    def show_area(self, lat: float, lon: float, degrees: float = AREA_DEG) -> None:
        if self.get_width() <= 0:
            self._show_later = (lat, lon, degrees)
            return
        self.view.width, self.view.height = self.get_width(), self.get_height()
        self.view.show(lat, lon, degrees)
        self.queue_draw()

    def groups(self) -> list[tuple[float, float, list[Station]]]:
        """Real receivers as drawn: single ones and groups. Rebuilt when the zoom or the data change."""
        v = self.view
        sx, sy = v.scale, v.scale * (v.scale_y / v.scale)
        key = (self._data_no, round(v.zoom, 3), round(v.width), round(v.height), round(sy / sx, 1))
        if key != self._groups_key:
            rx = [s for s in self.stations if self._groupable(s)]
            self._groups = []
            for idx in cluster([(s.lon, s.lat) for s in rx], CELL_PX / sx, CELL_PX / sy):
                members = [rx[i] for i in idx]
                self._groups.append((sum(s.lon for s in members) / len(members),
                                     sum(s.lat for s in members) / len(members), members))
            self._groups_key = key
        return self._groups

    @staticmethod
    def _groupable(s: Station) -> bool:
        return s.kind is StationKind.SDR and bool(s.address) and s.id != LIVE_STATION_ID

    @staticmethod
    def group_radius(n: int) -> float:
        return 6.0 if n == 1 else min(22.0, 11.0 + 2.6 * math.log2(n))

    def hit_group(self, x: float, y: float) -> list[Station] | None:
        """The receivers of the group under the pointer (a list of one for a single receiver)."""
        best, best_d = None, math.inf
        for lon, lat, members in self.groups():
            px, py = self.view.to_screen(lon, lat)
            d = math.hypot(px - x, py - y)
            if d <= self.group_radius(len(members)) + 6 and d < best_d:
                best, best_d = members, d
        return best

    def open_group(self, members: list[Station]) -> None:
        """Zoom in until the group falls apart; receivers at one spot (or the last zoom step) are listed instead."""
        lons, lats = [s.lon for s in members], [s.lat for s in members]
        span = max(max(lons) - min(lons), (max(lats) - min(lats)) * 1.6)
        v = self.view
        if span * v.scale * (v.max_zoom / v.zoom) < CELL_PX or v.zoom >= v.max_zoom * .98:
            if self._on_group:
                self._on_group(members)
            return
        across = max(span * 1.8, v.width / (v.scale * 6))                  # never more than six times closer at once
        v.show((max(lats) + min(lats)) / 2, (max(lons) + min(lons)) / 2, min(across, v.width / (v.scale * 1.8)))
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
                self.click(sx, sy)
        self._drag_origin = None

    def click(self, x: float, y: float) -> None:
        station = self.hit(x, y)
        if station is None and (members := self.hit_group(x, y)):
            self.open_group(members)
            return
        self.select(station)

    def hit(self, x: float, y: float) -> Station | None:
        """What plays now wins, then voice servers over the receivers around them (they are drawn on top too)."""
        live = [s for s in self.stations if s.id == LIVE_STATION_ID]
        ptt = [s for s in self.stations if s.kind is StationKind.PTT]
        for group in (live, ptt, [s for s in self.stations if s.kind is StationKind.SDR and not self._groupable(s)]):
            sid = nearest([(s.id, *self.station_point(s)) for s in group], x, y, 13)
            if sid is not None:
                return next(s for s in group if s.id == sid)
        members = self.hit_group(x, y)
        return members[0] if members and len(members) == 1 else None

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
        self.set_cursor_from_name("pointer" if h or self.hit_group(x, y) else None)
        if h != self.hovered:
            self.hovered = h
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
        # the land path is stored as (lon, -lat): screen y = h/2 + (center_lat - lat) * scale_y, as in Viewport.to_screen
        cr.translate(v.width / 2 - v.center_lon * s + dx * s, v.height / 2 + v.center_lat * v.scale_y)
        cr.scale(s, v.scale_y)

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

        # graticule every 30°, only while the whole world is shown (closer in it is just noise)
        step = 30
        cr.set_source_rgba(*p.rgba("map_grid", .9 if v.zoom < 3 else 0))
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
            cr.append_path(self._land_path if v.zoom < 6 else self._land_smooth)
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
        if self._show_later is not None:
            (lat, lon, degrees), self._show_later = self._show_later, None
            v.show(lat, lon, degrees)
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

        taken: list[tuple[float, float, float, float]] = []        # labels never cover each other
        self._cities(cr, w, h, taken)
        self._receivers(cr, w, h, taken)
        r = 6.0
        # demo receivers, voice servers, and on top what plays now
        for s in sorted((x for x in self.stations if not self._groupable(x)),
                        key=lambda st: (st.id == LIVE_STATION_ID, st.kind is StationKind.PTT)):
            x, y = self.station_point(s)
            if not (-20 < x < w + 20 and -20 < y < h + 20):
                continue
            if s.id == LIVE_STATION_ID or s.address and s.address in self.playing:
                glow_dot(cr, x, y, r + 2, p["green"], halo=2.6 + .6 * math.sin(2 * math.pi * self._phase), strength=.5)
                self._ring(cr, x, y, r + 2)
                self._label(cr, s.name, x, y + r + 16, taken, w, h, p.rgba("green"), bold=True, force=True)
            elif s.kind is StationKind.PTT:
                glow_dot(cr, x, y, r, p["map_ptt"], halo=2.2, strength=.35)
                self._ring(cr, x, y, r)
                if s.address and v.scale >= 12:
                    self._label(cr, s.name, x, y + r + 14, taken, w, h, p.rgba("map_ptt"), bold=True)
            else:
                glow_dot(cr, x, y, r * .7, p["map_sdr"], halo=2.0, strength=.25)

        for s, strong in ((self.hovered, False), (self.selected, True)):
            if s is None:
                continue
            x, y = self.station_point(s)
            col = p["map_ptt"] if s.kind is StationKind.PTT else p["map_sdr"]
            cr.set_source_rgba(*col, .95 if strong else .6)
            cr.set_line_width(2 if strong else 1.5)
            cr.arc(x, y, r + 6, 0, 2 * math.pi)
            cr.stroke()
            if (strong and not self.details_open) or (not strong and s != self.selected):
                self._bubble(cr, s, x, y, w, h)

    def _ring(self, cr: cairo.Context, x: float, y: float, r: float) -> None:
        cr.set_source_rgba(*self.palette.rgba("map_ocean", .95))
        cr.set_line_width(1.6)
        cr.arc(x, y, r + .8, 0, 2 * math.pi)
        cr.stroke()

    def _label(self, cr: cairo.Context, s: str, x: float, y: float, taken: list, w: int, h: int, rgba, *,
               size: float = 12.5, bold: bool = False, force: bool = False) -> bool:
        """A centred label with a halo, left out when it would cover another one."""
        s = map_name(s)
        s = s if len(s) <= 26 else s[:25].rstrip() + "…"
        cr.select_font_face("Ubuntu Sans", cairo.FONT_SLANT_NORMAL,
                            cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(size)
        tw = cr.text_extents(s).x_advance
        box = (x - tw / 2 - 3, y - size, x + tw / 2 + 3, y + 4)
        if not force and (box[2] < 0 or box[0] > w or box[3] < 0 or box[1] > h or any(
                box[0] < t[2] and box[2] > t[0] and box[1] < t[3] and box[3] > t[1] for t in taken)):
            return False
        taken.append(box)
        cr.move_to(x - tw / 2, y)
        cr.text_path(s)
        cr.set_source_rgba(*self.palette.rgba("map_ocean", .85))
        cr.set_line_width(3)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()
        cr.move_to(x - tw / 2, y)
        cr.set_source_rgba(*rgba)
        cr.show_text(s)
        cr.new_path()                    # text leaves a current point: the next circle would get a line to it
        return True

    def _cities(self, cr: cairo.Context, w: int, h: int, taken: list) -> None:
        v, p = self.view, self.palette
        rank = visible_rank(v.scale)
        marks = [(lon, lat, self.group_radius(len(m))) for lon, lat, m in self.groups()]
        for lon, lat, rr in marks:                                   # names keep clear of the numbered groups
            x, y = v.to_screen(lon, lat)
            if -40 < x < w + 40 and -40 < y < h + 40:
                taken.append((x - rr, y - rr, x + rr, y + rr))
        for name, lat, lon, need in sorted(CITIES, key=lambda c: c[3]):
            if need > rank:
                break
            x, y = v.to_screen(lon, lat)
            if not (0 < x < w and 0 < y < h):
                continue
            col = p.rgba("text_dim")
            if any(self._label(cr, name, x + dx, y + dy, taken, w, h, col) for dx, dy in ((0, -7), (0, 17))):
                cr.set_source_rgba(*col)
                cr.arc(x, y, 2, 0, 2 * math.pi)
                cr.fill()

    def _receivers(self, cr: cairo.Context, w: int, h: int, taken: list) -> None:
        v, p = self.view, self.palette
        for lon, lat, members in self.groups():
            x, y = v.to_screen(lon, lat)
            if not (-30 < x < w + 30 and -30 < y < h + 30):
                continue
            n = len(members)
            rr = self.group_radius(n)
            if n == 1:
                s = members[0]
                faint = s.protocol == "websdr" or (s.users_max > 0 and s.users >= s.users_max)
                cr.arc(x, y, rr, 0, 2 * math.pi)
                cr.set_source_rgba(*p["map_sdr"], .30 if faint else 1)       # full, or only for a web browser
                cr.fill_preserve()
                cr.set_source_rgba(*(p.rgba("map_sdr") if faint else p.rgba("map_ocean", .9)))
                cr.set_line_width(1.4)
                cr.stroke()
                if v.scale >= LABEL_SCALE:
                    self._label(cr, s.name, x, y + rr + 13, taken, w, h, p.rgba("text"))
                continue
            cr.arc(x, y, rr, 0, 2 * math.pi)
            cr.set_source_rgba(*p.rgba("panel2", .94))
            cr.fill_preserve()
            cr.set_source_rgba(*p.rgba("map_sdr"))
            cr.set_line_width(2)
            cr.stroke()
            size = 13 if n < 100 else 12
            text(cr, str(n), x, y + size * .36, size, p.rgba("map_sdr"), bold=True, align="center")
            cr.new_path()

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
    """Map canvas with view chips, zoom buttons, a legend, and a details card at the bottom. Clicking a marker only
    shows what it is; the button in the card connects."""

    def __init__(self, palette: Palette, on_select: Callable[[Station | None], None] | None = None,
                 on_connect: Callable[[Station], None] | None = None,
                 on_show_receivers: Callable[[], None] | None = None,
                 on_disconnect: Callable[[], None] | None = None,
                 home: Callable[[], tuple[float, float] | None] | None = None,
                 now_playing: Callable[[], str] | None = None) -> None:
        super().__init__()
        self._on_connect, self._on_disconnect = on_connect, on_disconnect
        self._home = home or (lambda: None)
        self._now_playing = now_playing or (lambda: "")
        self.add_css_class("lw-map-frame")
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self._external_select = on_select
        self.canvas = MapCanvas(palette, self._selected, self._show_group)
        self.set_child(self.canvas)

        views = Gtk.Box(spacing=6, halign=Gtk.Align.START, valign=Gtk.Align.START, margin_top=12, margin_start=12)
        self.area_btn = self._chip(views, _("My area"), _("The surroundings of your place"), self.show_home)
        self.poland_btn = self._chip(views, _("Poland"), _("The whole of Poland"),
                                     lambda: self.canvas.show_area(52.1, 19.2, 15.0))
        self._chip(views, _("World"), _("Show the whole world"), self.canvas.reset_view)
        self.add_overlay(views)

        buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["lw-overlay-buttons"],
                          halign=Gtk.Align.END, valign=Gtk.Align.CENTER, margin_end=12, margin_top=60)
        for icon, tip, cb in (("list-add-symbolic", _("Zoom in"), self.canvas.zoom_in),
                              ("list-remove-symbolic", _("Zoom out"), self.canvas.zoom_out)):
            b = Gtk.Button(icon_name=icon, tooltip_text=tip)
            b.connect("clicked", lambda _b, f=cb: f())
            buttons.append(b)
        self.receivers_btn = Gtk.Button(icon_name="view-refresh-symbolic",
                                        tooltip_text=_("Show public web receivers (downloads the lists)"))
        if on_show_receivers is not None:
            self.receivers_btn.connect("clicked", lambda _b: on_show_receivers())
        else:
            self.receivers_btn.set_visible(False)
        buttons.append(self.receivers_btn)
        self.add_overlay(buttons)

        self.badge = Gtk.Label(label=_("DEMO DATA"), css_classes=["lw-demo-tag"], halign=Gtk.Align.START, wrap=True,
                               tooltip_text=_("Stations, positions and links are examples. No network is used."))
        self.add_overlay(self._legend())

        self.details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=["lw-map-details"],
                               valign=Gtk.Align.END, margin_start=12, margin_end=12, margin_bottom=12, visible=False)
        self.add_overlay(self.details)

    @staticmethod
    def _chip(box: Gtk.Box, label: str, tip: str, action: Callable[[], None]) -> Gtk.Button:
        b = Gtk.Button(label=label, css_classes=["lw-chip", "lw-map-chip"], tooltip_text=tip)
        b.connect("clicked", lambda _b: action())
        box.append(b)
        return b

    def show_home(self) -> None:
        """The user's place, or the whole world while it is not known."""
        home = self._home()
        if home is None:
            self.canvas.reset_view()
        else:
            self.canvas.show_area(*home)

    def set_live(self, servers: int, receivers: int) -> None:
        """Live map: real voice servers and KiwiSDR receivers, no demo stations or links."""
        self._live = True
        self.badge.set_label(_("LIVE • {s} SERVERS • {n} RECEIVERS").format(s=servers, n=receivers))
        self.badge.add_css_class("live")
        self.badge.set_tooltip_text(_("Blue: voice servers, Mumble or FRN (approximate position; people online "
                                      "now for Mumble). Amber: public web receivers; a number is a group, click it to come closer. "
                                      "Pale: full, or it works only in a web browser."))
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
                      halign=Gtk.Align.END, valign=Gtk.Align.START, margin_top=12, margin_end=12)
        self._legend_labels: dict[str, Gtk.Label] = {}
        self._legend_rows: dict[str, Gtk.Box] = {}
        for kind, label in (("live", _("Playing now")), ("ptt", _("PTT station")), ("sdr", _("SDR receiver")),
                            ("link", _("Demo link (illustrative)"))):
            row = Gtk.Box(spacing=7)
            swatch = Gtk.DrawingArea(content_width=16, content_height=12)
            swatch.set_draw_func(self._swatch, kind)
            row.append(swatch)
            lbl = Gtk.Label(label=label, xalign=0)
            row.append(lbl)
            box.append(row)
            self._legend_labels[kind], self._legend_rows[kind] = lbl, row
        box.append(self.badge)
        return box

    def _swatch(self, _a: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int, kind: str) -> None:
        p = self.canvas.palette
        if kind in ("ptt", "sdr", "live"):
            cr.set_source_rgb(*p[{"ptt": "map_ptt", "sdr": "map_sdr", "live": "green"}[kind]])
            cr.arc(w / 2, h / 2, 4.5, 0, 2 * math.pi)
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
            self._clear_details()
        else:
            self._show_details(station)
        if self._external_select:
            self._external_select(station)

    def _clear_details(self) -> None:
        self.details.set_visible(False)
        self.canvas.details_open = False
        while (child := self.details.get_first_child()) is not None:
            self.details.remove(child)

    def refresh_details(self) -> None:
        """The sound started or stopped: the open card offers the matching button."""
        if self.canvas.selected is not None and self.details.get_visible():
            self._show_details(self.canvas.selected)

    def _head(self, kind: str, css: str, title: str, *suffix: Gtk.Widget) -> None:
        row = Gtk.Box(spacing=12)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        col.append(Gtk.Label(label=kind, xalign=0, css_classes=["lw-pop-kind", css]))
        col.append(Gtk.Label(label=title, xalign=0, css_classes=["lw-pop-title"], ellipsize=3, tooltip_text=title))
        row.append(col)
        for w in suffix:
            row.append(w)
        close = Gtk.Button(icon_name="window-close-symbolic", css_classes=["flat"], valign=Gtk.Align.START,
                           tooltip_text=_("Close"))
        close.connect("clicked", lambda _b: self.canvas.select(None))
        row.append(close)
        self.details.append(row)

    def _show_group(self, members: list[Station]) -> None:
        """Receivers at one spot: pick one by name."""
        self.canvas.select(None)
        self._head(_("SDR RECEIVERS"), "sdr", _("{n} receivers in one place").format(n=len(members)))
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=4, column_spacing=6, row_spacing=6)
        for s in members[:GROUP_ROWS]:
            b = Gtk.Button(css_classes=["lw-chip", "lw-map-chip"], tooltip_text=s.address,
                           child=Gtk.Label(label=s.name or s.address, ellipsize=3, max_width_chars=28))
            b.connect("clicked", lambda _b, st=s: self.canvas.select(st))
            flow.append(b)
        self.details.append(flow)
        if len(members) > GROUP_ROWS:
            self.details.append(Gtk.Label(label=_("and {n} more").format(n=len(members) - GROUP_ROWS), xalign=0,
                                          css_classes=["lw-note"]))
        self.canvas.details_open = True
        self.details.set_visible(True)

    def _show_details(self, s: Station) -> None:
        self._clear_details()
        real = bool(s.address) and s.id != LIVE_STATION_ID
        server = real and s.kind is StationKind.PTT
        playing = s.id == LIVE_STATION_ID or real and s.address in self.canvas.playing
        if s.kind is StationKind.PTT:
            kind = _("VOICE SERVER") + (f" · {s.protocol.upper()}" if s.protocol else "") if s.address else _("PTT STATION")
        else:
            kind = _("SDR RECEIVER")
        place = f"{s.city}, {s.country}" if s.country else s.city
        info = []
        if place:
            info.append(_("{place} (approximate)").format(place=place) if server else place)
        if server:
            info.append(server_status_text(s))
            if s.online and s.users_max:
                info.append(_("{n} online").format(n=s.users))
        elif s.kind is StationKind.PTT:
            info.append(_("{n} users").format(n=s.users))
        elif real and s.users_max:
            info.append(_("listeners {n}/{m}").format(n=s.users, m=s.users_max))
        if s.detail:
            info.append(s.detail)
        note = ""
        btn = None
        if playing:
            btn = Gtk.Button(label=_("Disconnect"), css_classes=["lw-stop-btn"])
            btn.connect("clicked", lambda _b: self._on_disconnect and self._on_disconnect())
        elif server:
            note = _("Real people, run by its owner.")
            btn = Gtk.Button(label=_("Connect and talk"), css_classes=["lw-connect-btn"])
        elif real:
            note = {"openwebrx": _("Often VHF/UHF: airports, ports, railway. Its tuner is shared by all listeners."),
                    "websdr": _("It works only in a web browser.")}.get(s.protocol, _("Short wave, 0–30 MHz."))
            full = s.users_max > 0 and s.users >= s.users_max
            btn = Gtk.Button(label=_("Open in browser") if s.protocol == "websdr" else _("All places taken") if full
                             else _("Listen here"), css_classes=["lw-connect-btn"], sensitive=not full)
        else:
            note = _("Demo station — example position, not a live connection.")
        if btn is not None:
            btn.set_valign(Gtk.Align.CENTER)
            if not playing:
                btn.connect("clicked", lambda _b, st=s: self._connect(st))
                now = self._now_playing()
                if now and s.protocol != "websdr":
                    note += " " + _("Stops what plays now: {name}.").format(name=now)
        self._head(kind, s.kind.value, s.name, *([btn] if btn is not None else []))
        for line in (" • ".join(info), note):
            if line:
                self.details.append(Gtk.Label(label=line, xalign=0, css_classes=["lw-map-info"], ellipsize=3,
                                              tooltip_text=f"{line}\n{s.address}" if s.address else line))
        self.canvas.details_open = True
        self.details.set_visible(True)
        x, y = self.canvas.station_point(s)          # the marker must not end up under the card that describes it
        w, h = self.canvas.view.width, self.canvas.view.height
        if 0 <= x <= w and h - DETAILS_PX < y <= h:
            self.canvas.view.pan_pixels(0, h - DETAILS_PX - 20 - y)

    def _connect(self, station: Station) -> None:
        if self._on_connect is not None:
            self._on_connect(station)


def _walk(widget: Gtk.Widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        yield from _walk(child)
        child = child.get_next_sibling()
