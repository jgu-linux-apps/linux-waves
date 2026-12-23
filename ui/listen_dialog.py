"""WHAT TO LISTEN TO: one category (airports, ports, railway, radio amateurs, PMR446, satellites) at a time.

Shows what can really be heard: bands of the connected receiver that reach into the category, nearby
OpenWebRX receivers (their bands are asked only when the user presses Check), quick channels that are fixed
internationally and, for airports, live tower audio on LiveATC (opened in the browser)."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import _  # noqa: E402
from core.models import PublicReceiver, ReceiverStatus  # noqa: E402
from modules.world_sdr.directory import home_from_timezone, system_timezone  # noqa: E402
from modules.world_sdr.listen import (Category, channels_in, distance_km, matching_bands,  # noqa: E402
                                      search_places, towers_near)

if TYPE_CHECKING:
    from app.context import AppContext

    from .receiver_panel import ReceiverPanel

NEARBY = 8


def _esc(text: str) -> str:
    return GLib.markup_escape_text(text)


def home_of(ctx: "AppContext") -> tuple[tuple[float, float] | None, str]:
    """The place the user picked, else the time zone's main city (approximate)."""
    s = ctx.settings
    if s.home_lat is not None and s.home_lon is not None:
        return (s.home_lat, s.home_lon), s.home_place
    tz = system_timezone()
    home = home_from_timezone(tz)
    return home, (_("time zone {tz} (approximate)").format(tz=tz) if home else "")


class ListenDialog(Adw.Dialog):
    def __init__(self, ctx: "AppContext", panel: "ReceiverPanel", cat: Category) -> None:
        super().__init__(title=_(cat.title), content_width=700, content_height=720)
        self.ctx, self.panel, self.cat = ctx, panel, cat
        self._checked: dict[str, tuple] = {}       # address -> (info or None, error text)
        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        self.page = Adw.PreferencesPage()
        view.set_content(self.page)
        self.set_child(view)
        self._groups: list[Adw.PreferencesGroup] = []
        self.rebuild()

    # ---------------------------------------------------------------- building
    def _group(self, title: str = "", description: str = "") -> Adw.PreferencesGroup:
        g = Adw.PreferencesGroup(title=_esc(title), description=_esc(description) if description else None)
        self.page.add(g)
        self._groups.append(g)
        return g

    def rebuild(self) -> None:
        for g in self._groups:
            self.page.remove(g)
        self._groups = []
        cat = self.cat
        top = self._group()
        intro = Gtk.Box(spacing=12, margin_bottom=4)
        intro.append(Gtk.Image(icon_name=cat.icon, pixel_size=40, css_classes=["lw-listen-icon"]))
        intro.append(Gtk.Label(label=_(cat.about), wrap=True, xalign=0, hexpand=True))
        top.add(intro)
        home, place = home_of(self.ctx)
        self.place_row = Adw.EntryRow(title=_("Where you are (city or airport)"), text=self.ctx.settings.home_place,
                                      show_apply_button=True)
        self.place_row.connect("apply", lambda r: self._set_place(r.get_text()))
        top.add(self.place_row)
        if place and not self.ctx.settings.home_place:
            top.add(Adw.ActionRow(title=_("Distances from"), subtitle=_esc(place)))
        self._connected_group()
        self._nearby_group(home, place)
        if cat.id == "air":
            self._towers_group(home)
        note = self._group()
        note.add(Gtk.Label(label=_("You may listen. Do not record, publish or pass on what you hear in messages "
                                   "not meant for you."), wrap=True, xalign=0, css_classes=["lw-note"]))

    def _set_place(self, text: str) -> None:
        found = search_places(text, 1)
        if not found:
            self.place_row.add_css_class("error")
            self.place_row.set_title(_("Place not found – try another spelling or an airport code (GDN, EPGD)"))
            return
        p = found[0]
        s = self.ctx.settings
        s.home_place, s.home_lat, s.home_lon = p.name, p.lat, p.lon
        self.ctx.save_settings()
        self.rebuild()

    def _connected_group(self) -> None:
        st = self.ctx.receiver_state
        if st.status is not ReceiverStatus.CONNECTED or st.info is None:
            return
        g = self._group(_("Connected receiver: {name}").format(name=st.info.name or st.address))
        bands = matching_bands(st.info, self.cat)
        if not bands:
            g.add(Adw.ActionRow(title=_("This receiver has no band for this"),
                                subtitle=_("Pick one of the receivers below.")))
            return
        for b in bands:
            current = (st.info.kind != "openwebrx") or b.id == st.band_id
            sub = f"{b.start_hz / 1e6:.3f}–{b.stop_hz / 1e6:.3f} MHz"
            row = Adw.ActionRow(title=_esc(b.name), subtitle=_esc(sub))
            if current:
                row.add_suffix(Gtk.Label(label=_("tuned here"), css_classes=["lw-live-tag"], valign=Gtk.Align.CENTER))
            elif b.id:
                btn = Gtk.Button(label=_("Switch band"), valign=Gtk.Align.CENTER, css_classes=["lw-chip"],
                                 tooltip_text=_("Retunes this receiver for every listener, not only for you"))
                btn.connect("clicked", lambda _b, bid=b.id: self._switch(bid))
                row.add_suffix(btn)
            g.add(row)
            if current:
                window = st.band_hi_hz > st.band_lo_hz and st.info.kind != "usb"      # the own tuner goes anywhere
                lo, hi = (st.band_lo_hz, st.band_hi_hz) if window else (b.start_hz, b.stop_hz)
                for ch in channels_in(lo, hi, self.cat):
                    crow = Adw.ActionRow(title=_esc(_(ch.label)), subtitle=f"{ch.hz / 1e6:.5f} MHz {ch.mode}")
                    tune = Gtk.Button(label=_("Listen"), valign=Gtk.Align.CENTER, css_classes=["lw-connect-btn"])
                    tune.connect("clicked", lambda _b, c=ch: self._tune(c.hz / 1000, c.mode))
                    crow.add_suffix(tune)
                    g.add(crow)

    def _nearby(self, home) -> list[PublicReceiver]:
        d = self.ctx.directory
        if d is None:
            return []
        rx = [r for r in d.receivers if r.info.kind == "openwebrx"]
        if home is None:
            return rx[:NEARBY]
        far = math.inf
        rx.sort(key=lambda r: distance_km(*home, r.info.lat, r.info.lon) if r.info.lat is not None else far)
        return rx[:NEARBY]

    def _nearby_group(self, home, place: str) -> None:
        kiwi = any(lo < 30e6 for lo, _hi in self.cat.ranges)
        title = _("OpenWebRX receivers near {place}").format(place=self.ctx.settings.home_place or _("you"))
        g = self._group(title, _("The list does not say which bands a receiver has: Check asks that one "
                                 "receiver (one request each)."))
        if self.ctx.directory is None:
            row = Adw.ActionRow(title=_("The receiver list is not loaded yet"))
            btn = Gtk.Button(label=_("Download the list"), valign=Gtk.Align.CENTER, css_classes=["lw-chip"])
            btn.connect("clicked", lambda b: self._load_directory(b))
            row.add_suffix(btn)
            g.add(row)
            return
        items = self._nearby(home)
        if items:
            all_btn = Gtk.Button(label=_("Check all {n}").format(n=len(items)), valign=Gtk.Align.CENTER,
                                 css_classes=["lw-chip"],
                                 tooltip_text=_("Asks each of these {n} receivers once for its bands").format(
                                     n=len(items)))
            all_btn.connect("clicked", lambda _b: [self._check(r) for r in items if r.address not in self._checked])
            g.set_header_suffix(all_btn)
        for r in items:
            g.add(self._receiver_row(r, home))
        if kiwi:
            g.add(Adw.ActionRow(title=_("Short wave: any KiwiSDR receiver"),
                                subtitle=_("Use Find receiver and the KiwiSDR type.")))

    def _receiver_row(self, r: PublicReceiver, home) -> Adw.ActionRow:
        parts = []
        if home and r.info.lat is not None:
            parts.append(_("{km} km").format(km=f"{distance_km(*home, r.info.lat, r.info.lon):,.0f}".replace(",", " ")))
        info, error = self._checked.get(r.address, (None, ""))
        if error:
            parts.append(error)
        elif info is not None:
            bands = matching_bands(info, self.cat)
            parts.append(_("fits: {bands}").format(bands=", ".join(b.name for b in bands)) if bands
                         else _("no band for this"))
        else:
            parts.append(_("bands not checked"))
        row = Adw.ActionRow(title=_esc(r.info.name), subtitle=_esc(" • ".join(parts)), subtitle_lines=2)
        if info is None and not error:
            btn = Gtk.Button(label=_("Check"), valign=Gtk.Align.CENTER, css_classes=["lw-chip"])
            btn.connect("clicked", lambda _b: self._check(r))
            row.add_suffix(btn)
        elif info is not None and matching_bands(info, self.cat):
            btn = Gtk.Button(label=_("Connect"), valign=Gtk.Align.CENTER, css_classes=["lw-connect-btn"])
            btn.connect("clicked", lambda _b: self._connect(r, info))
            row.add_suffix(btn)
        return row

    def _towers_group(self, home) -> None:
        towers = towers_near(*home) if home else []
        if not towers:
            return
        g = self._group(_("Live tower audio (LiveATC)"),
                        _("LiveATC volunteers stream some towers. Opens LiveATC's own page in your browser."))
        for km, t in towers:
            status = {True: _("on air"), False: _("off air"), None: _("unknown")}[t.up]
            parts = []
            if km != math.inf:
                parts.append(_("{km} km").format(km=f"{km:,.0f}".replace(",", " ")))
            parts.append(_("{status} on {date}").format(status=status, date=t.checked) if t.checked else status)
            row = Adw.ActionRow(title=_esc(t.name), subtitle=_esc(" • ".join(parts)))
            btn = Gtk.Button(label=_("Open in browser"), valign=Gtk.Align.CENTER, css_classes=["lw-chip"],
                             tooltip_text=t.url)
            btn.connect("clicked", lambda _b, u=t.url: Gtk.UriLauncher.new(u).launch(self.get_root(), None, None,
                                                                                    None))
            row.add_suffix(btn)
            g.add(row)

    # ---------------------------------------------------------------- actions
    def _load_directory(self, button: Gtk.Button) -> None:
        button.set_sensitive(False)
        button.set_label(_("Downloading…"))

        def failed(exc: BaseException) -> None:
            button.set_sensitive(True)
            button.set_label(str(exc)[:60])
        if not self.ctx.load_directory(lambda _d: self.rebuild(), failed):
            failed(RuntimeError(_("Network access is not available")))

    def _check(self, r: PublicReceiver) -> None:
        if self.ctx.runner is None:
            return
        from modules.world_sdr.openwebrx import probe_status

        def done(info) -> None:
            self._checked[r.address] = (info, "")
            self.rebuild()

        def failed(exc: BaseException) -> None:
            self._checked[r.address] = (None, str(exc)[:80])
            self.rebuild()
        self._checked[r.address] = (None, _("asking…"))
        self.rebuild()
        self.ctx.runner.submit(probe_status(r.address), on_done=done, on_error=failed)

    def _connect(self, r: PublicReceiver, info) -> None:
        bands = matching_bands(info, self.cat)
        self.panel.want_band(self.cat, [b.name for b in bands])
        self.close()
        self.panel.connect_to(r)

    def _switch(self, band_id: str) -> None:
        self.close()
        self.panel.switch_band_to(band_id)

    def _tune(self, khz: float, mode: str) -> None:
        self.panel.set_tuning(khz, mode, send=True)
        self.close()
