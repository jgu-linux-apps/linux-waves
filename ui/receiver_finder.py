"""Find a public receiver (KiwiSDR, OpenWebRX, WebSDR): list with search, type, sorting and distance.

The OpenWebRX list (receiverbook.de) says nothing about bands; "Bands" asks that one receiver for its
status.json when the user clicks it. WebSDR uses its own closed browser protocol: it opens in the browser."""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import Directory, PublicReceiver  # noqa: E402
from modules.world_sdr.directory import (distance_km, filter_receivers, home_from_timezone,  # noqa: E402
                                         sort_receivers, system_timezone)

if TYPE_CHECKING:
    from app.context import AppContext

SORTS = (("near", N_("Nearest first")), ("free", N_("Most free places")), ("name", N_("Name")))
KINDS = (("", N_("All types")), ("kiwisdr", N_("KiwiSDR (0–30 MHz)")), ("openwebrx", N_("OpenWebRX (VHF/UHF…)")),
         ("websdr", N_("WebSDR (browser only)")))
KIND_LABEL = {"kiwisdr": "KiwiSDR", "openwebrx": "OpenWebRX", "websdr": "WebSDR"}
NEAR_KM = 150           # "near a place" from the search box
MAX_ROWS = 150          # enough to choose from; keeps the list fast


class ReceiverFinder(Adw.Dialog):
    def __init__(self, ctx: "AppContext", on_connect: Callable[[PublicReceiver], None]) -> None:
        super().__init__(title=_("Find a receiver"), content_width=820, content_height=660)
        self.ctx = ctx
        self._on_connect = on_connect
        self._items: list[PublicReceiver] = []
        self._search_source = 0
        self._bands: dict[str, str] = {}          # address -> band text the receiver gave on request
        self.tz = system_timezone()
        s = ctx.settings
        self.home = ((s.home_lat, s.home_lon) if s.home_lat is not None and s.home_lon is not None
                     else home_from_timezone(self.tz))
        self._near: str = ""              # place found from the search text ("Gdańsk"): receivers around it

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text=_("Download the list again"))
        self.refresh.connect("clicked", lambda *_a: self.load(force=True))
        header.pack_start(self.refresh)
        view.add_top_bar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_start=16, margin_end=16,
                      margin_top=8, margin_bottom=12)
        controls = Gtk.Box(spacing=8)
        self.search = Gtk.SearchEntry(hexpand=True, placeholder_text=_("Search: name, call sign or a city (Gdańsk)"))
        self.search.connect("search-changed", lambda *_a: self._refill())
        controls.append(self.search)
        self.sort = Gtk.DropDown(model=Gtk.StringList.new([_(label) for _k, label in SORTS]),
                                 tooltip_text=_("Sort order"))
        if self.home is None:
            self.sort.set_selected(1)
        self.sort.connect("notify::selected", lambda *_a: self._refill())
        controls.append(self.sort)
        self.kind = Gtk.DropDown(model=Gtk.StringList.new([_(label) for _k, label in KINDS]),
                                 tooltip_text=_("Receiver type"))
        self.kind.connect("notify::selected", lambda *_a: self._refill())
        controls.append(self.kind)
        box.append(controls)

        # where distances are measured from: the place the user picked (shared with LISTEN TO), else time zone
        near = Gtk.Box(spacing=8)
        near.append(Gtk.Image(icon_name="find-location-symbolic", css_classes=["lw-label-dim"]))
        near.append(Gtk.Label(label=_("Near:"), css_classes=["lw-label-dim"]))
        self.place = Gtk.Entry(text=s.home_place, width_chars=22,
                               placeholder_text=_("your city or airport (Enter)"),
                               tooltip_text=_("Receivers are sorted by distance from this place"))
        self.place.connect("activate", lambda e: self._set_place(e.get_text()))
        near.append(self.place)
        self.place_note = Gtk.Label(css_classes=["lw-label-dim"], xalign=0)
        near.append(self.place_note)
        box.append(near)

        filters = Gtk.Box(spacing=16)
        self.only_free = Gtk.CheckButton(label=_("Only with free places"), active=True)
        self.only_free.connect("toggled", lambda *_a: self._refill())
        filters.append(self.only_free)
        self.covers = Gtk.CheckButton(label=_("Covers {khz:.0f} kHz").format(khz=ctx.settings.sdr_frequency_khz),
                                      active=False)
        self.covers.connect("toggled", lambda *_a: self._refill())
        filters.append(self.covers)
        filters.append(Gtk.Box(hexpand=True))
        self.count = Gtk.Label(css_classes=["lw-label-dim"])
        filters.append(self.count)
        box.append(filters)

        self.stack = Gtk.Stack(vexpand=True)
        self.spinner = Adw.Spinner(width_request=32, height_request=32)
        loading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, valign=Gtk.Align.CENTER)
        loading.append(self.spinner)
        loading.append(Gtk.Label(label=_("Downloading the public receiver list…"), css_classes=["lw-label-dim"]))
        self.stack.add_named(loading, "loading")
        self.error = Adw.StatusPage(icon_name="network-offline-symbolic", title=_("The list is not available"))
        retry = Gtk.Button(label=_("Try again"), halign=Gtk.Align.CENTER, css_classes=["pill"])
        retry.connect("clicked", lambda *_a: self.load(force=True))
        self.error.set_child(retry)
        self.stack.add_named(self.error, "error")
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.list.set_placeholder(Gtk.Label(label=_("No receiver matches."), margin_top=24, margin_bottom=24,
                                            css_classes=["lw-label-dim"]))
        scroller = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.stack.add_named(scroller, "list")
        box.append(self.stack)

        self.source = Gtk.Label(xalign=0, wrap=True, css_classes=["lw-note"])
        box.append(self.source)
        view.set_content(box)
        self.set_child(view)

        if ctx.directory is not None:
            self._loaded(ctx.directory)
        else:
            self.load()

    # ---------------------------------------------------------------- data
    def load(self, force: bool = False) -> None:
        self.stack.set_visible_child_name("loading")
        self.refresh.set_sensitive(False)
        if not self.ctx.load_directory(self._loaded, self._failed, force=force):
            self._failed(RuntimeError(_("Network access is not available")))

    def _loaded(self, d: Directory) -> None:
        self.refresh.set_sensitive(True)
        self._items = list(d.receivers)
        when = time.strftime("%H:%M", time.localtime(d.fetched_at)) if d.fetched_at else "?"
        s = self.ctx.settings
        home = (_("Distances from {place}.").format(place=s.home_place) if s.home_lat is not None else
                _("Distances from your time zone ({tz}), approximate.").format(tz=self.tz)
                if self.home else _("Distances unknown (time zone not recognised)."))
        self.source.set_label(_("{n} public receivers • list from {source}, {time} • {home} Linux Waves contacts "
                                "no receiver until you press Connect.").format(
                                    n=len(self._items), source=d.source, time=when, home=home))
        self.stack.set_visible_child_name("list")
        self._refill()

    def _failed(self, exc: BaseException) -> None:
        self.refresh.set_sensitive(True)
        self.error.set_description(str(exc))
        self.stack.set_visible_child_name("error")

    def _set_place(self, text: str) -> None:
        from modules.world_sdr.listen import search_places
        found = search_places(text, 1) if text.strip() else []
        s = self.ctx.settings
        if text.strip() and not found:
            self.place_note.set_label(_("not found – try a bigger city nearby or an airport code (GDN)"))
            return
        if found:
            s.home_place, s.home_lat, s.home_lon = found[0].name, found[0].lat, found[0].lon
            self.place.set_text(found[0].name)
        else:
            s.home_place, s.home_lat, s.home_lon = "", None, None
        self.ctx.save_settings()
        self.home = (s.home_lat, s.home_lon) if s.home_lat is not None else home_from_timezone(self.tz)
        self.place_note.set_label("")
        self.sort.set_selected(0)
        self._refill()

    def _refill(self) -> None:
        if not self._items:
            return
        khz = self.ctx.settings.sdr_frequency_khz if self.covers.get_active() else None
        kind = KINDS[min(self.kind.get_selected(), len(KINDS) - 1)][0]
        text = self.search.get_text()
        items = filter_receivers(self._items, text, self.only_free.get_active(), khz, kind)
        key = SORTS[min(self.sort.get_selected(), len(SORTS) - 1)][0]
        centre, self._near = self.home, ""
        if not items and len(text.strip()) >= 3:
            # most lists carry coordinates but no town name: a known place in the search box means "near it"
            from modules.world_sdr.listen import search_places
            if found := search_places(text, 1):
                centre, self._near = (found[0].lat, found[0].lon), found[0].name
                items = [r for r in filter_receivers(self._items, "", self.only_free.get_active(), khz, kind)
                         if r.info.lat is not None and r.info.lon is not None
                         and distance_km(*centre, r.info.lat, r.info.lon) <= NEAR_KM]
                key = "near"
        items = sort_receivers(items, key, centre)
        self._centre = centre
        n = _("{n} shown").format(n=len(items)) if len(items) <= MAX_ROWS else \
            _("first {m} of {n}").format(m=MAX_ROWS, n=len(items))
        self.count.set_label(_("{n} within {km} km of {place}").format(n=len(items), km=NEAR_KM, place=self._near)
                             if self._near else n)
        while (row := self.list.get_row_at_index(0)) is not None:
            self.list.remove(row)
        for rx in items[:MAX_ROWS]:
            self.list.append(self._row(rx))

    def _row(self, rx: PublicReceiver) -> Gtk.Widget:
        i = rx.info
        parts = [x for x in (i.location,) if x]
        centre = getattr(self, "_centre", None) or self.home
        if centre and i.lat is not None and i.lon is not None:
            parts.append(_("{km} km").format(km=f"{distance_km(*centre, i.lat, i.lon):,.0f}".replace(",", " ")))
        parts.insert(0, KIND_LABEL.get(i.kind, i.kind))
        if rx.address in self._bands:
            parts.append(self._bands[rx.address])
        elif i.max_hz > i.min_hz:
            parts.append(_("{lo:.0f}–{hi:.0f} MHz").format(lo=i.min_hz / 1e6, hi=i.max_hz / 1e6))
        elif i.kind == "openwebrx":
            parts.append(_("bands: press Bands to ask the receiver"))
        if i.antenna:
            parts.append(i.antenna)
        row = Adw.ActionRow(title=GLib.markup_escape_text(i.name), subtitle=GLib.markup_escape_text(" • ".join(parts)),
                            subtitle_lines=3, title_lines=1)
        if i.users_known:
            users = Gtk.Label(label=f"{i.users}/{i.users_max}", css_classes=["lw-rx-users"] +
                              (["full"] if rx.free <= 0 else []), valign=Gtk.Align.CENTER,
                              tooltip_text=_("Listeners now / places"))
            row.add_suffix(users)
        if i.kind == "openwebrx":
            bands = Gtk.Button(label=_("Bands"), valign=Gtk.Align.CENTER, css_classes=["lw-chip"],
                               tooltip_text=_("Ask this one receiver which bands it has (one request)"))
            bands.connect("clicked", lambda b, r=rx, a=row: self._ask_bands(r, a, b))
            row.add_suffix(bands)
        if i.kind == "websdr":
            btn = Gtk.Button(label=_("Open in browser"), valign=Gtk.Align.CENTER, css_classes=["lw-connect-btn"],
                             tooltip_text=rx.address)
            btn.connect("clicked", lambda _b, r=rx: self._open_browser(r))
        else:
            btn = Gtk.Button(label=_("Connect"), valign=Gtk.Align.CENTER, css_classes=["lw-connect-btn"],
                             sensitive=rx.connectable, tooltip_text=rx.address)
            btn.connect("clicked", lambda _b, r=rx: self._connect(r))
        row.add_suffix(btn)
        return row

    def _ask_bands(self, rx: PublicReceiver, row: Adw.ActionRow, button: Gtk.Button) -> None:
        if self.ctx.runner is None:
            return
        from modules.world_sdr.openwebrx import probe_status
        button.set_sensitive(False)
        button.set_label(_("Asking…"))

        def done(info) -> None:
            names = [b.name for b in info.bands]
            text = (_("bands: {names}").format(names=", ".join(names)) if names else _("bands: none listed"))
            if info.users_max:
                text += " • " + _("up to {n} listeners").format(n=info.users_max)
            self._bands[rx.address] = text
            button.set_label(_("Bands"))
            button.set_sensitive(True)
            row.set_subtitle(GLib.markup_escape_text(self._subtitle_with(rx, text)))

        def failed(exc: BaseException) -> None:
            button.set_label(_("Bands"))
            button.set_sensitive(True)
            row.set_subtitle(GLib.markup_escape_text(self._subtitle_with(rx, str(exc))))
        self.ctx.runner.submit(probe_status(rx.address), on_done=done, on_error=failed)

    def _subtitle_with(self, rx: PublicReceiver, extra: str) -> str:
        i = rx.info
        parts = [KIND_LABEL.get(i.kind, i.kind)] + [x for x in (i.location,) if x]
        centre = getattr(self, "_centre", None) or self.home
        if centre and i.lat is not None and i.lon is not None:
            parts.append(_("{km} km").format(km=f"{distance_km(*centre, i.lat, i.lon):,.0f}".replace(",", " ")))
        parts.append(extra)
        return " • ".join(parts)

    def _open_browser(self, rx: PublicReceiver) -> None:
        Gtk.UriLauncher.new(rx.address).launch(self.get_root(), None, None, None)

    def _connect(self, rx: PublicReceiver) -> None:
        self.close()
        self._on_connect(rx)
