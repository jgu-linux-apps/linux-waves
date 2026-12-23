"""FIND tab (v0.0.11, before that a dialog): public receivers (KiwiSDR, OpenWebRX, WebSDR) with search, type,
sorting and distance, and which of them really receive what the user wants to hear.

The OpenWebRX list (receiverbook.de) says nothing about bands. With a service chosen (Ports, Railway…), "Check the
nearest" asks a few receivers once each for their status.json, only on that click; the answers are shared with the
WORLD SDR tiles. The line above the list always says what is going on and what to do next. WebSDR uses its own
closed browser protocol: it opens in the browser."""
from __future__ import annotations

import math
import time
from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import Directory, PublicReceiver, ReceiverState, ReceiverStatus  # noqa: E402
from modules.world_sdr.directory import (distance_km, filter_receivers, home_from_timezone,  # noqa: E402
                                         sort_receivers, system_timezone)
from modules.world_sdr.listen import CATEGORIES, Category, matching_bands  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

    from .listen_bar import ListenBar

SORTS = (("near", N_("Nearest first")), ("free", N_("Most free places")), ("name", N_("Name")))
KINDS = (("", N_("All types")), ("kiwisdr", N_("KiwiSDR (0–30 MHz)")), ("openwebrx", N_("OpenWebRX (VHF/UHF…)")),
         ("websdr", N_("WebSDR (browser only)")))
KIND_LABEL = {"kiwisdr": "KiwiSDR", "openwebrx": "OpenWebRX", "websdr": "WebSDR"}
NEAR_KM = 150           # "near a place" from the search box
MAX_ROWS = 150          # enough to choose from; keeps the list fast
CHECK_N = 8             # receivers asked per click
SERVICE_ROWS = 40       # nearest receivers listed for a service


class ReceiverFinder(Gtk.Box):
    def __init__(self, ctx: "AppContext", on_connect: Callable[[PublicReceiver], None], listen: "ListenBar",
                 on_voice_servers: Callable[[], None] | None = None,
                 on_back: Callable[[], None] | None = None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=["lw-panel"])
        self.ctx = ctx
        self.listen = listen                      # its answers about bands and its place are shared
        self._on_connect = on_connect
        self._items: list[PublicReceiver] = []
        self._own: list[PublicReceiver] = []      # addresses typed here that answered
        self.cat: Category | None = None          # the service looked for; None = any receiver
        self._asking: set[str] = set()
        self._ask_total = 0
        self._outcome: dict[str, str] = {}        # address -> why it could not be played, with the time
        self._last_state: tuple = ()
        self.tz = system_timezone()
        s = ctx.settings
        self.home = ((s.home_lat, s.home_lon) if s.home_lat is not None and s.home_lon is not None
                     else home_from_timezone(self.tz))
        self._near: str = ""              # place found from the search text ("Gdańsk"): receivers around it
        self._centre = self.home

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_start=14, margin_end=14,
                      margin_top=12, margin_bottom=10, vexpand=True)
        top = Gtk.Box(spacing=8)
        if on_back is not None:
            self.back_btn = Gtk.Button(icon_name="go-previous-symbolic", css_classes=["lw-overlay-btn"],
                                       valign=Gtk.Align.CENTER, tooltip_text=_("Back to the start page"))
            self.back_btn.connect("clicked", lambda _b: on_back())
            top.append(self.back_btn)
        top.append(Gtk.Label(label=_("Find receivers"), xalign=0, hexpand=True, css_classes=["lw-listen-q"]))
        if on_voice_servers is not None:
            voice = Gtk.Button(label=_("Voice servers…"), css_classes=["lw-chip"],
                               tooltip_text=_("Servers where you can talk, not only listen"))
            voice.connect("clicked", lambda *_a: on_voice_servers())
            top.append(voice)
        self.refresh = Gtk.Button(icon_name="view-refresh-symbolic", css_classes=["lw-chip"],
                                  tooltip_text=_("Download the list again"))
        self.refresh.connect("clicked", lambda *_a: self.load(force=True))
        top.append(self.refresh)
        box.append(top)

        # what should the receiver have a band for?
        tiles = Gtk.Box(spacing=6, homogeneous=True)
        self.services: dict[str, Gtk.ToggleButton] = {}
        first = None
        for cid, title, icon, tip, cat in [("", _("Anything"), "system-search-symbolic", _("Every public receiver"), None)] + \
                [(c.id, _(c.title), c.icon, _(c.about), c) for c in CATEGORIES]:
            v = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
            v.append(Gtk.Image(icon_name=icon, pixel_size=16))
            v.append(Gtk.Label(label=title, css_classes=["lw-tile-title"], ellipsize=3))
            b = Gtk.ToggleButton(child=v, css_classes=["lw-listen-tile"], tooltip_text=f"{title}\n{tip}")
            if first is None:
                first = b
                b.set_active(True)                # before its handler is connected: nothing to refill yet
            else:
                b.set_group(first)
            self.services[cid] = b
            b.connect("toggled", self._service_toggled, cat)
            tiles.append(b)
        box.append(tiles)

        # what is going on, and the one thing to do next
        self.note_box = Gtk.Box(spacing=10, css_classes=["lw-find-note"])
        self.note_icon = Gtk.Image(icon_name="dialog-information-symbolic", valign=Gtk.Align.CENTER)
        self.note_box.append(self.note_icon)
        self.note = Gtk.Label(xalign=0, wrap=True, hexpand=True, css_classes=["lw-find-text"])
        self.note_box.append(self.note)
        self.check_btn = Gtk.Button(css_classes=["lw-connect-btn"], valign=Gtk.Align.CENTER, visible=False,
                                    tooltip_text=_("One short question to each of them: which bands do you have?"))
        self.check_btn.connect("clicked", lambda *_a: self.check_nearest())
        self.note_box.append(self.check_btn)
        box.append(self.note_box)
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
        self.place_note = Gtk.Label(css_classes=["lw-label-dim"], xalign=0, hexpand=True, ellipsize=3)
        near.append(self.place_note)
        self.count = Gtk.Label(css_classes=["lw-label-dim"])
        near.append(self.count)
        box.append(near)

        self.filters = filters = Gtk.Box(spacing=16)
        self.only_free = Gtk.CheckButton(label=_("Only with free places"), active=True)
        self.only_free.connect("toggled", lambda *_a: self._refill())
        filters.append(self.only_free)
        self.covers = Gtk.CheckButton(label=_("Covers {khz:.0f} kHz").format(khz=ctx.settings.sdr_frequency_khz),
                                      active=False)
        self.covers.connect("toggled", lambda *_a: self._refill())
        filters.append(self.covers)
        box.append(filters)

        self.stack = Gtk.Stack(vexpand=True, vhomogeneous=False)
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
        self.scroller = scroller = Gtk.ScrolledWindow(child=self.list, vexpand=True, min_content_height=96,
                                                            hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.stack.add_named(scroller, "list")
        box.append(self.stack)

        own = Gtk.Box(spacing=8)
        own.append(Gtk.Label(label=_("I know an address:"), css_classes=["lw-label-dim"]))
        self.own_entry = Gtk.Entry(hexpand=True, placeholder_text=_("https://… or host:port"),
                                   tooltip_text=_("A receiver that is not on the lists, for example your own"))
        self.own_entry.set_input_purpose(Gtk.InputPurpose.URL)
        self.own_entry.connect("activate", lambda *_a: self.check_address())
        own.append(self.own_entry)
        self.own_btn = Gtk.Button(label=_("Check"), css_classes=["lw-chip"])
        self.own_btn.connect("clicked", lambda *_a: self.check_address())
        own.append(self.own_btn)
        box.append(own)

        self.source = Gtk.Label(xalign=0, ellipsize=3, css_classes=["lw-note"])
        box.append(self.source)
        self.append(box)

    def shown(self) -> None:
        """The tab was opened: the public list is downloaded now (or reused), not before."""
        self._sync_place()
        if self.ctx.directory is not None:
            self._loaded(self.ctx.directory)
        elif self.stack.get_visible_child_name() != "loading" or not self._items:
            self.load()

    # ---------------------------------------------------------------- messages
    def say(self, text: str, kind: str = "info") -> None:
        """kind: info, busy, good, bad."""
        self.note.set_label(text)
        self.note_icon.set_from_icon_name({"busy": "content-loading-symbolic", "good": "object-select-symbolic",
                                           "bad": "dialog-warning-symbolic"}.get(kind, "dialog-information-symbolic"))
        self.note_box.set_css_classes(["lw-find-note", kind])

    def _explain(self) -> None:
        """The line above the list, from what is known now."""
        cat = self.cat
        waiting = self._to_ask() if cat is not None else []
        self.check_btn.set_visible(bool(waiting) and not self._asking)
        self.check_btn.set_label(_("Check the nearest {n}").format(n=min(CHECK_N, len(waiting))))
        if self._asking:
            self.say(_("Asking the receivers: {done} of {total} answered…").format(
                done=self._ask_total - len(self._asking), total=self._ask_total), "busy")
            return
        if not self._items:
            return
        if cat is None and self.list.get_row_at_index(0) is None:
            self.say(_("Nothing matches. Clear the search, turn off “Only with free places” or choose all types."), "bad")
            return
        if cat is None:
            self.say(_("Choose above what you want to hear: Linux Waves then checks which receivers near you "
                       "really have it. Or search the whole list."))
            return
        title = _(cat.title)
        rows = self._service_items()
        have = [x for x in rows if x[0] == 0]
        asked = [x for x in rows if x[0] in (0, 3)]
        silent = sum(1 for x in rows if x[0] == 2)
        if have:
            _rank, km, rx = have[0]
            text = _("{service}: {n} found. The nearest: {name}{km}.").format(
                service=title, n=len(have), name=rx.info.name, km=f", {self._km(km)}" if km != math.inf else "")
            if waiting:
                text += " " + _("There may be more: check the next ones.")
            self.say(text, "good")
        elif asked or silent:
            text = _("{service}: none of the {n} receivers asked has it.").format(service=title, n=len(asked) + silent)
            if silent:
                text += " " + _("Without an answer: {n}.").format(n=silent)
            text += " " + (_("Check the next ones, they are further away.") if waiting else
                           _("There are no more on the list. Try another place."))
            self.say(text, "bad")
        elif waiting:
            self.say(_("{service}: the public list does not say which receivers have it. Check the nearest ones; "
                       "each is asked once.").format(service=title))
        else:
            self.say(_("{service}: no receiver on the list matches. Clear the search or try another place.").format(
                service=title), "bad")

    def on_state(self, st: ReceiverState) -> None:
        """The connection changed: a full or broken receiver is explained here and marked in the list."""
        key = (st.status, st.address)
        if key == self._last_state:
            return                                # levels arrive several times a second
        self._last_state = key
        if st.status in (ReceiverStatus.BUSY, ReceiverStatus.ERROR) and st.address:
            when = time.strftime("%H:%M")
            self._outcome[st.address] = (_("full at {time}") if st.status is ReceiverStatus.BUSY else
                                         _("could not connect at {time}")).format(time=when)
        elif st.status is ReceiverStatus.CONNECTED:
            self._outcome.pop(st.address, None)
        parent = self.get_parent()
        if not isinstance(parent, Gtk.Stack) or parent.get_visible_child() is not self:
            return                                # another tab is open; this one refreshes when it is opened
        self._refill()
        if st.status in (ReceiverStatus.BUSY, ReceiverStatus.ERROR):
            name = st.info.name if st.info is not None and st.info.name else st.address
            self.say(f"{name}: {st.message} " + _("Pick another one from the list."), "bad")
        elif st.status is ReceiverStatus.CONNECTED:
            self.say(_("You are listening. The frequency and the bands are under “Show spectrum”."), "good")
        elif st.status in (ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING):
            self.say(_("Connecting…"), "busy")

    # ---------------------------------------------------------------- which receivers have the service
    def _service_toggled(self, b: Gtk.ToggleButton, cat: Category | None) -> None:
        if not b.get_active():
            return
        self.cat = cat
        for w in (self.filters, self.kind, self.sort):
            w.set_visible(cat is None)            # with a service: nearest first, only receivers that can be asked
        self._refill()

    def _known(self, rx: PublicReceiver) -> tuple:
        """(ReceiverInfo or None, error): the answer this receiver gave, here or in WORLD SDR."""
        if rx in self._own:
            return rx.info, ""
        return self.listen._checked.get(rx.address, (None, ""))

    def _service_items(self) -> list[tuple[int, float, PublicReceiver]]:
        """(rank, km, receiver): 0 has the service, 1 not asked yet, 2 no answer, 3 does not have it."""
        cat, out = self.cat, []
        if cat is None:
            return out
        text = self.search.get_text()
        centre, near = self._place_from(text)
        for rx in self._own + filter_receivers(self._items, "" if near else text):
            kind = rx.info.kind
            if kind == "websdr" or (kind == "kiwisdr" and not matching_bands(rx.info, cat)):
                continue
            i = rx.info
            km = distance_km(*centre, i.lat, i.lon) if centre and i.lat is not None and i.lon is not None else math.inf
            info, error = (rx.info, "") if kind == "kiwisdr" else self._known(rx)
            rank = (0 if matching_bands(info, cat) else 3) if info is not None else 2 if error else 1
            out.append((rank, km, rx))
        out.sort(key=lambda x: x[1])
        out = out[:SERVICE_ROWS]
        out.sort(key=lambda x: (x[0], x[1]))
        return out

    def _to_ask(self) -> list[PublicReceiver]:
        return [rx for rank, _km, rx in self._service_items() if rank == 1 and rx.address not in self._asking]

    def check_nearest(self) -> None:
        batch = self._to_ask()[:CHECK_N]
        if not batch or self.ctx.runner is None:
            return
        self._ask_total = len(batch)
        self._asking = {rx.address for rx in batch}
        for rx in batch:
            self._ask(rx)
        self._explain()

    def _ask(self, rx: PublicReceiver) -> None:
        from modules.world_sdr.openwebrx import probe_status

        def finish(info, error: str) -> None:
            self.listen._checked[rx.address] = (info, error)
            self._asking.discard(rx.address)
            if self._asking:
                self._explain()                   # only the counter: the list does not jump under the mouse
            else:
                self._refill()
        self.ctx.runner.submit(probe_status(rx.address), on_done=lambda info: finish(info, ""),
                               on_error=lambda e: finish(None, str(e)[:80] or _("no answer")))

    # ---------------------------------------------------------------- an address the user knows
    def check_address(self) -> None:
        text = self.own_entry.get_text().strip()
        if not text or self.ctx.receiver is None or self.ctx.runner is None:
            return
        self.own_btn.set_sensitive(False)
        self.say(_("Asking {address}…").format(address=text), "busy")

        def done(info) -> None:
            from modules.world_sdr import openwebrx
            from modules.world_sdr.router import receiver_key
            self.own_btn.set_sensitive(True)
            address = openwebrx.normalize_url(text) if info.kind == "openwebrx" else receiver_key(text)
            self._own = [PublicReceiver(address, info)] + [o for o in self._own if o.address != address]
            self._refill()
            bands = ", ".join(b.name for b in info.bands[:6])
            self.say(_("{name} answered: it is a {kind} receiver.").format(
                name=info.name or address, kind=KIND_LABEL.get(info.kind, info.kind)) +
                (" " + _("bands: {names}").format(names=bands) if bands else "") + " " +
                _("It is first on the list."), "good")

        def failed(exc: BaseException) -> None:
            self.own_btn.set_sensitive(True)
            self.say(_("{address} does not answer like a receiver: {error}").format(address=text, error=str(exc)[:120]),
                     "bad")
        self.ctx.runner.submit(self.ctx.receiver.probe(text), on_done=done, on_error=failed)

    # ---------------------------------------------------------------- data
    def load(self, force: bool = False) -> None:
        self.stack.set_visible_child_name("loading")
        self.refresh.set_sensitive(False)
        self.check_btn.set_visible(False)
        self.say(_("Downloading the public receiver list…"), "busy")
        if not self.ctx.load_directory(self._loaded, self._failed, force=force):
            self._failed(RuntimeError(_("Network access is not available")))

    def _loaded(self, d: Directory) -> None:
        self.refresh.set_sensitive(True)
        self._items = list(d.receivers)
        self._refresh_source()
        self.stack.set_visible_child_name("list")
        self._refill()

    def _failed(self, exc: BaseException) -> None:
        self.refresh.set_sensitive(True)
        self.error.set_description(str(exc))
        self.say(_("The list is not available: {error}").format(error=str(exc)[:120]), "bad")
        self.stack.set_visible_child_name("error")

    def _refresh_source(self) -> None:
        d = self.ctx.directory
        if d is None:
            return
        when = time.strftime("%H:%M", time.localtime(d.fetched_at)) if d.fetched_at else "?"
        s = self.ctx.settings
        home = (_("Distances from {place}.").format(place=s.home_place) if s.home_lat is not None else
                _("Distances from your time zone ({tz}), approximate.").format(tz=self.tz)
                if self.home else _("Distances unknown (time zone not recognised)."))
        text = (_("{n} public receivers • list from {source}, {time} • {home} Linux Waves contacts "
                                "no receiver until you press Check, Bands or Connect.").format(
                                    n=len(self._items), source=d.source, time=when, home=home))
        self.source.set_label(text)
        self.source.set_tooltip_text(text)                    # one line here, all of it on hover

    def refresh_place(self) -> None:
        self._refill()
        self._refresh_source()

    def _sync_place(self) -> None:
        s = self.ctx.settings
        self.home = (s.home_lat, s.home_lon) if s.home_lat is not None else home_from_timezone(self.tz)
        if self.place.get_focus_child() is None or not self.place.get_focus_child().has_focus():
            self.place.set_text(s.home_place)     # never under the user's fingers

    def _set_place(self, text: str) -> None:
        if text.strip():
            if not self.listen.set_place(text):   # one place for this tab, WORLD SDR and the map
                self.place_note.set_label(_("not found – try a bigger city nearby or an airport code (GDN)"))
                return
        else:
            s = self.ctx.settings
            s.home_place, s.home_lat, s.home_lon = "", None, None
            self.ctx.save_settings()
        self._sync_place()
        self.place_note.set_label("")
        self.sort.set_selected(0)
        self._refill()

    def _place_from(self, text: str) -> tuple[tuple[float, float] | None, str]:
        """Most lists carry coordinates but no town name: a city in the search box means "near it"."""
        from modules.world_sdr.listen import exact_city, search_places
        if city := exact_city(text):
            return (city[0].lat, city[0].lon), city[0].name
        if len(text.strip()) >= 3 and not filter_receivers(self._items, text):
            if found := search_places(text, 1):
                return (found[0].lat, found[0].lon), found[0].name
        return self.home, ""

    def _refill(self) -> None:
        if not self._items and not self._own:
            return
        self._sync_place()                        # it can also be changed in WORLD SDR
        if self.cat is not None:
            rows = self._service_items()
            self._centre, self._near = self._place_from(self.search.get_text())
            self._fill([rx for _rank, _km, rx in rows])
            self.count.set_label(_("{n} nearest").format(n=len(rows)))
            self._explain()
            return
        khz = self.ctx.settings.sdr_frequency_khz if self.covers.get_active() else None
        kind = KINDS[min(self.kind.get_selected(), len(KINDS) - 1)][0]
        text = self.search.get_text()
        key = SORTS[min(self.sort.get_selected(), len(SORTS) - 1)][0]
        centre, self._near = self._place_from(text)
        free = self.only_free.get_active()
        if self._near:
            # around the city, and those named after it in any language ("Warszawa" also finds "Warsaw")
            from modules.world_sdr.listen import exact_city
            city = exact_city(text)
            named = {r.address for n in (city[1] if city else ()) for r in filter_receivers(self._items, n)}
            items = [r for r in filter_receivers(self._items, "", free, khz, kind) if r.address in named or (
                r.info.lat is not None and r.info.lon is not None
                and distance_km(*centre, r.info.lat, r.info.lon) <= NEAR_KM)]
            key = "near"
        else:
            items = filter_receivers(self._items, text, free, khz, kind)
        items = sort_receivers(items, key, centre)
        self._centre = centre
        n = _("{n} shown").format(n=len(items)) if len(items) <= MAX_ROWS else \
            _("first {m} of {n}").format(m=MAX_ROWS, n=len(items))
        self.count.set_label(_("{n} near {place}").format(n=len(items), place=self._near) if self._near else n)
        self._fill(self._own + items[:MAX_ROWS])
        self._explain()

    def _fill(self, items: list[PublicReceiver]) -> None:
        adj = self.scroller.get_vadjustment()
        at = adj.get_value()
        while (row := self.list.get_row_at_index(0)) is not None:
            self.list.remove(row)
        for rx in items:
            self.list.append(self._row(rx))
        if at:                                    # Connect redraws the rows: stay where the user was
            GLib.idle_add(lambda: adj.set_value(at) and False)

    @staticmethod
    def _km(km: float) -> str:
        return _("{km} km").format(km=f"{km:,.0f}".replace(",", " "))

    def _subtitle(self, rx: PublicReceiver) -> str:
        i = rx.info
        info, error = self._known(rx)
        parts = [KIND_LABEL.get(i.kind, i.kind)]
        if rx in self._own:
            parts.append(_("your address"))
        if i.location:
            parts.append(i.location)
        if self._centre and i.lat is not None and i.lon is not None:
            parts.append(self._km(distance_km(*self._centre, i.lat, i.lon)))
        if outcome := self._outcome.get(self._key(rx)):
            parts.append(outcome)
        if self.cat is not None and i.kind == "openwebrx":
            fit = matching_bands(info, self.cat)
            if fit:
                parts.append(_("has {bands}").format(bands=", ".join(b.name for b in fit)))
            elif info is not None:
                parts.append(_("no band for this"))
            else:
                parts.append(error or _("bands not checked"))
        elif info is not None and i.kind == "openwebrx":
            names = ", ".join(b.name for b in info.bands)
            parts.append(_("bands: {names}").format(names=names) if names else _("bands: none listed"))
            if info.users_max:
                parts.append(_("up to {n} listeners").format(n=info.users_max))
        elif error:
            parts.append(error)
        elif i.max_hz > i.min_hz:
            parts.append(_("{lo:.0f}–{hi:.0f} MHz").format(lo=i.min_hz / 1e6, hi=i.max_hz / 1e6))
        elif i.kind == "openwebrx":
            parts.append(_("bands: press Bands to ask the receiver"))
        if i.antenna:
            parts.append(i.antenna)
        return " • ".join(parts)

    def _row(self, rx: PublicReceiver) -> Gtk.Widget:
        i = rx.info
        row = Adw.ActionRow(title=GLib.markup_escape_text(i.name or rx.address),
                            subtitle=GLib.markup_escape_text(self._subtitle(rx)), subtitle_lines=3, title_lines=1)
        fit = self.cat is not None and matching_bands(self._known(rx)[0] if i.kind == "openwebrx" else i, self.cat)
        if fit:
            row.add_prefix(Gtk.Image(icon_name="object-select-symbolic", css_classes=["lw-find-has"],
                                     tooltip_text=_("Has a band for {service}").format(service=_(self.cat.title))))
        if i.users_known:
            users = Gtk.Label(label=f"{i.users}/{i.users_max}", css_classes=["lw-rx-users"] +
                              (["full"] if rx.free <= 0 else []), valign=Gtk.Align.CENTER,
                              tooltip_text=_("Listeners now / places"))
            row.add_suffix(users)
        if i.kind == "openwebrx" and self._known(rx)[0] is None:
            bands = Gtk.Button(label=_("Bands"), valign=Gtk.Align.CENTER, css_classes=["lw-chip"],
                               tooltip_text=_("Ask this one receiver which bands it has (one request)"))
            bands.connect("clicked", lambda b, r=rx, a=row: self._ask_bands(r, a, b))
            row.add_suffix(bands)
        if i.kind == "websdr":
            btn = Gtk.Button(label=_("Open in browser"), valign=Gtk.Align.CENTER, css_classes=["lw-connect-btn"],
                             tooltip_text=rx.address)
            btn.connect("clicked", lambda _b, r=rx: self._open_browser(r))
        elif self._playing(rx):
            btn = Gtk.Label(label=_("you are listening"), css_classes=["lw-live-tag"], valign=Gtk.Align.CENTER)
        else:
            btn = Gtk.Button(label=_("Connect"), valign=Gtk.Align.CENTER, css_classes=["lw-connect-btn"],
                             sensitive=rx.connectable, tooltip_text=rx.address)
            btn.connect("clicked", lambda _b, r=rx: self._connect(r))
        row.add_suffix(btn)
        return row

    def _playing(self, rx: PublicReceiver) -> bool:
        st = self.ctx.receiver_state
        if st.status is not ReceiverStatus.CONNECTED:
            return False
        return self._key(rx) == st.address

    @staticmethod
    def _key(rx: PublicReceiver) -> str:
        """The address as the connection state spells it."""
        from modules.world_sdr.router import receiver_key
        try:
            return receiver_key(rx.address)
        except ValueError:
            return rx.address

    def _ask_bands(self, rx: PublicReceiver, row: Adw.ActionRow, button: Gtk.Button) -> None:
        if self.ctx.runner is None:
            return
        from modules.world_sdr.openwebrx import probe_status
        button.set_sensitive(False)
        button.set_label(_("Asking…"))

        def finish(info, error: str) -> None:
            self.listen._checked[rx.address] = (info, error)
            button.set_label(_("Bands"))
            button.set_sensitive(True)
            button.set_visible(info is None)      # it answered: nothing more to ask
            row.set_subtitle(GLib.markup_escape_text(self._subtitle(rx)))
            if self.cat is not None:
                self._explain()
        self.ctx.runner.submit(probe_status(rx.address), on_done=lambda info: finish(info, ""),
                               on_error=lambda e: finish(None, str(e)[:80] or _("no answer")))

    def _open_browser(self, rx: PublicReceiver) -> None:
        Gtk.UriLauncher.new(rx.address).launch(self.get_root(), None, None, None)

    def _connect(self, rx: PublicReceiver) -> None:
        if self.cat is not None and rx.info.kind == "openwebrx":
            fit = matching_bands(self._known(rx)[0], self.cat)
            if fit:                               # offers this band once connected; never switches it by itself
                self.listen.panel.want_band(self.cat, [b.name for b in fit])
        self._on_connect(rx)
