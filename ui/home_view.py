"""LISTEN, first page (v0.0.12): railway, ports and airports near the user, one large button each, with a moving picture
and what can be heard right now.

Everything behind the buttons is the station lists' own work (station_list.py): they find a public receiver, ask
before moving a shared tuner and follow the voice. While this page is on the screen, the few receivers behind the cards
are asked now and then whether they have a free place (seat_watch.py); nothing plays before a click."""
from __future__ import annotations

import math
import time
from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import ReceiverState, ReceiverStatus  # noqa: E402
from modules.world_sdr import railways  # noqa: E402
from modules.world_sdr.airfields import Airfield  # noqa: E402
from modules.world_sdr.languages import country_at  # noqa: E402
from modules.world_sdr.listen import BY_ID, distance_km  # noqa: E402
from modules.world_sdr.seats import FREE, FULL, SILENT  # noqa: E402
from modules.world_sdr.shortwave import Programme  # noqa: E402

from .antenna_bar import AntennaBar  # noqa: E402
from .cards import BAD, GOOD, OFF, SceneCard, big_tile, set_side  # noqa: E402
from .place_button import PlaceButton  # noqa: E402
from .seat_watch import SeatWatch  # noqa: E402
from .world_dialog import WorldDialog, for_place, language_text  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

    from .listen_bar import ListenBar

CARDS = (("rail", N_("Railway"), N_("Train drivers and dispatchers. Short calls with silence in between.")),
         ("sea", N_("Ports and ships"), N_("Harbour masters and ships. Quiet for minutes, then a short call.")),
         ("air", N_("Airports"), N_("Towers and pilots. You hear most when aircraft take off and land.")))
SIDE = {FREE: (N_("free"), "lw-ok"), FULL: (N_("taken"), ""), SILENT: (N_("no answer"), "")}
LOOK_S = 60                  # how often the page looks whether an answer has become too old
WORLD_TRIES = 5
OTHERS = 6                   # other cities with a free receiver that a card offers
SOON_S = 45.0                # a receiver that gives up this soon after a click was not a real answer to it
DAY, NIGHT = (9500.0, "31 m"), (6050.0, "49 m")     # broadcast bands of the receiver panel that carry far by day, by night


class Card(SceneCard):
    """One service: what can be heard now, a button that just plays it, and the places near the user."""

    def __init__(self, home: "HomeView", cat_id: str, title: str, about: str) -> None:
        super().__init__(cat_id, home.ctx.theme.palette, title, about)
        self.home, self.cat_id = home, cat_id
        self.stations = home.listen.lists[cat_id]
        self._rows: dict[str, Gtk.ListBoxRow] = {}
        self._side: dict[str, tuple[str, str]] = {}
        self._key: tuple | None = None
        self._action: Callable[[], None] = lambda: None
        self.play_btn.connect("clicked", lambda _b: self._action())
        self.list.connect("row-activated", lambda _l, row: home.play(cat_id, row.field) if row.field is not None else
                          home.play_far(cat_id, row.receiver))
        foot = Gtk.Box(spacing=4)
        self.more = Gtk.Button(label=_("All channels and receivers…"), css_classes=["flat", "lw-more"],
                               halign=Gtk.Align.START, hexpand=True)
        self.more.connect("clicked", lambda _b: home.on_details(cat_id))
        foot.append(self.more)
        self.append(foot)
        # the large button is about the chosen city; free receivers elsewhere are only an option below it
        self.others = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["lw-list"])
        self.others.connect("row-activated", self._other_chosen)
        self._other_key: tuple = ()
        self.other_btn = Gtk.MenuButton(popover=Gtk.Popover(child=self.others), css_classes=["flat", "lw-more"],
                                        halign=Gtk.Align.CENTER, visible=False)
        self.insert_child_after(self.other_btn, self.play_btn)

    def refresh(self) -> None:
        self._refresh_rows()
        self._refresh_state()
        self.mark()

    # ---------------------------------------------------------------- the status line and the large button
    def _refresh_state(self) -> None:
        home, s = self.home, self.stations
        known = home.ctx.directory is not None
        fields = [f for _km, f in s.fields()]
        can_play = any(not f.note and f.channels and (not known or s.best(f) is not None) for f in fields)
        offer = s.offer()
        self._set_others(offer.others if offer.state in (FULL, SILENT) and not s._listening() else ())
        if home.watch.waiting == self.cat_id:
            self.set_state(BAD, _("waiting for a free place"), detail=_("Asking once a minute. It will play as soon as "
                                                                        "somebody leaves."))
            self._set_action(_("Stop waiting"), home.stop_waiting, quiet=True)
            return
        play = lambda: home.play(self.cat_id)     # noqa: E731
        if s._listening():
            self.set_state(GOOD, _("playing"), detail=s.name_at(home.ctx.receiver_state))
            self._set_action(_("Listen"), play)
        elif offer.state == FREE and offer.receiver.info.kind == "usb":
            self.set_state(GOOD, _("my antenna"), offer.receiver.info.location, self.about)
            self._set_action(_("Listen"), play)
        elif offer.state == FREE:
            where, _start, km = self._place(offer.receiver)
            far = km is not None and km >= 30
            self.set_state(GOOD, _("free"), where, _("The receiver is {km} km away: you hear what is going on there.").format(
                km=round(km)) if far else self.about)
            self._set_action(s.listen_label(offer.receiver) if far else _("Listen"), play)
        elif offer.far is not None and self.cat_id == "rail" and not fields:
            # not "the nearest receiver": trains of this country cannot be heard at all, these are trains elsewhere
            here, _name = home.listen.home()
            digital = here is not None and country_at(*here) in railways.DIGITAL_COUNTRIES
            self.set_state(OFF, _("digital here, cannot be heard") if digital else _("no railway receiver known here"),
                           detail=_("Below: places in other countries where trains can be heard."))
            self._set_action(s.listen_label(offer.far), lambda r=offer.far: home.play_far(self.cat_id, r), quiet=True)
        elif offer.far is not None and offer.state not in (FULL, SILENT):
            where, _start, km = self._place(offer.far)
            self.set_state(OFF, _("no receiver near you"), detail=_("There is a free receiver {where}, {km} km away").format(
                where=where, km=round(km or 0)))
            self._set_action(s.listen_label(offer.far), lambda r=offer.far: home.play_far(self.cat_id, r), quiet=True)
        elif offer.state == FULL:
            n = len(offer.waiting_for)
            places = offer.receiver.info.users_max or getattr(s.bar._info(offer.receiver), "users_max", 0)
            self.set_state(BAD, _("full"), self._place(offer.receiver)[0],
                           _("All {n} receivers near you are taken").format(n=n) if n > 1 else
                           _("The only receiver near you; places: {n}").format(n=places) if places else
                           _("It is the only receiver near you"))
            self._set_action(_("Wait for a place"), lambda: home.watch.wait(self.cat_id),
                             tip=_("Asks the receivers near you once a minute and plays when one has a free place"))
        elif can_play:
            if offer.state == SILENT:
                self.set_state(OFF, _("no answer"), self._place(offer.receiver)[0],
                               _("Check that your USB receiver is plugged in") if offer.receiver.info.kind == "usb" else
                               _("The receiver may be switched off now"))
            else:
                far = next((x for f in fields if known and (x := s.heard_from(f))), None)
                self.set_state("", "", detail=_("The receiver stands near {town}, {km} km away: you hear the trains there.")
                               .format(town=far[1], km=round(far[0])) if far else
                               _("Checking where there is a free place…") if home.watch.busy else self.about)
            self._set_action(_("Try again") if offer.state == SILENT else _("Listen"), play)
        else:
            self.set_state(OFF, _("no receiver near you"), detail=s.no_receiver()) if fields else \
                self.set_state("", "", detail=_("No list for this place yet. Receivers near you may still have it."))
            self._set_action(_("Find receivers"), lambda: home.on_finder(self.cat_id))

    def _set_action(self, label: str, action: Callable[[], None], quiet: bool = False, tip: str = "") -> None:
        self._action = action
        self.set_button(label, quiet)
        self.play_btn.set_tooltip_text(tip or None)

    def _set_others(self, receivers: tuple) -> None:
        places: dict[str, tuple] = {}                    # one receiver, the nearest, for each city
        for r in receivers:
            name, _start, km = self._place(r)
            town = railways.town_near(r.info.lat, r.info.lon) if km is not None else ""
            places.setdefault(town or name.strip("()") or r.info.name, (r, km))
        shown = list(places.items())[:OTHERS]
        self.other_btn.set_visible(bool(shown))
        key = tuple((name, r.address) for name, (r, _km) in shown)
        if key == self._other_key:
            return                                       # an open menu is not rebuilt under the pointer
        self._other_key = key
        self.other_btn.set_label(_("Elsewhere, free now ({n})").format(n=len(shown)))
        while (row := self.others.get_row_at_index(0)) is not None:
            self.others.remove(row)
        for name, (r, km) in shown:
            label = Gtk.Label(label=f"{name[:1].upper()}{name[1:]} • " + _("{km} km").format(km=round(km or 0)), xalign=0,
                              margin_start=10, margin_end=10, margin_top=8, margin_bottom=8)
            row = Gtk.ListBoxRow(child=label, tooltip_text=r.info.name)
            row.receiver = r
            self.others.append(row)

    def _other_chosen(self, _list: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        self.other_btn.popdown()
        self.home.play_far(self.cat_id, row.receiver)

    def _place(self, r) -> tuple[str, str, float | None]:
        """('in Krosno', 'from Krosno', km from the user)"""
        if r is None:
            return "", "", None
        here, _name = self.home.listen.home()
        km = distance_km(*here, r.info.lat, r.info.lon) if here and r.info.lat is not None and r.info.lon is not None else None
        return self.stations.where(r), self.stations.where(r, start=True), km

    # ---------------------------------------------------------------- the places
    def _refresh_rows(self) -> None:
        s, known = self.stations, self.home.ctx.directory is not None
        rows = [(km, f) for km, f in s.fields() if f.ident != "all"]                 # "all" is the large button
        playable = {f.ident: bool(f.channels) and (not known or s.best(f) is not None) for _km, f in rows}
        self._side = {}
        for _km, f in rows:
            word, css = SIDE.get(s.place_state(f) if known and playable[f.ident] else "", ("", ""))
            if (own := s.own(f)) is not None and s.seat(own) == FREE and f.channels:
                word, css = N_("my antenna"), "lw-ok"
            self._side[f.ident] = (_(word) if word else "" if playable[f.ident] or f.note else _("no receiver"), css)
        elsewhere = [] if rows else s.hinted()           # nothing here: the nearest places that can be heard
        for r in elsewhere:
            word, css = SIDE.get(s.seat(r), ("", ""))
            self._side[r.address] = (_(word) if word else "", css)
        key = (tuple(playable.items()), tuple(r.address for r in elsewhere), self.home.place.get_label())
        if key == self._key:
            return
        self._key, self._rows = key, {}
        self.clear()
        for km, f in rows:
            ok, name = playable[f.ident], _(f.name)
            tip = s.no_receiver(f) if not ok and not f.note else f"{name} • " + _("{km} km").format(km=f"{km:.0f}")
            row = self._rows[f.ident] = self.add_row(name, note=_(f.note) if f.note else "", active=ok, tip=tip)
            row.field = f
        for r in elsewhere:
            name, _start, km = self._place(r)
            name = name.strip("()") or r.info.name
            row = self._rows[r.address] = self.add_row(name[:1].upper() + name[1:], tip=f"{r.info.name} • " +
                                                       _("{km} km").format(km=f"{km or 0:.0f}"))
            row.field, row.receiver = None, r

    def mark(self) -> None:
        """Which places are being talked on or listened to; called several times a second."""
        states = self.stations.states()
        self.scene.set_lively("talking" in states.values())
        for ident, row in self._rows.items():
            state = states.get(ident, "")
            text, css = {"talking": (_("talking now"), "lw-ok"), "listening": (_("you are listening"), "lw-ok")}.get(
                state, self._side.get(ident, ("", "")))
            set_side(row, text, css)


class HomeView(Gtk.Box):
    def __init__(self, ctx: "AppContext", listen: "ListenBar", on_details: Callable[[str], None],
                 on_finder: Callable[[str], None]) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.ctx, self.listen, self.on_details, self.on_finder = ctx, listen, on_details, on_finder
        self._job = 0
        self._auto = ""                               # played by itself after waiting: full again means wait again
        self._world: list = []                        # short-wave receivers still to try
        self._world_at: tuple[str, float] = ("", 0.0)      # the one tried now, and since when
        self._wanted: tuple[float, str] = (NIGHT[0], "")   # what to tune it to, and what to say then
        self._auto_at = 0.0
        self._timer = 0
        self.watch = SeatWatch(ctx, listen, self.refresh, self._place_is_free)
        top = Gtk.Box(spacing=8, margin_start=4, margin_end=4)
        top.append(Gtk.Label(label=_("What do you want to listen to?"), xalign=0, hexpand=True, ellipsize=3,
                             css_classes=["lw-home-q"]))
        top.append(Gtk.Image(icon_name="find-location-symbolic", css_classes=["lw-label-dim"]))
        top.append(Gtk.Label(label=_("Near:"), css_classes=["lw-label-dim"]))
        self.place = PlaceButton(ctx, listen.set_place)
        top.append(self.place)
        self.append(top)
        self.antenna = AntennaBar(ctx, listen)
        self.append(self.antenna)
        cards = Gtk.Box(spacing=12, homogeneous=True, vexpand=True)
        self.cards = {cid: Card(self, cid, _(title), _(about)) for cid, title, about in CARDS}
        for card in self.cards.values():
            cards.append(card)
        self.append(cards)
        head = Gtk.Box(spacing=8, margin_start=4)
        head.append(Gtk.Label(label=_("Almost always works"), xalign=0, hexpand=True, css_classes=["lw-home-sub"]))
        sat = BY_ID["sat"]
        box = Gtk.Box(spacing=6)
        box.append(Gtk.Image(icon_name=sat.icon, pixel_size=16))
        box.append(Gtk.Label(label=_("Satellites…")))
        self.sat_btn = Gtk.Button(child=box, css_classes=["flat", "lw-more"], tooltip_text=_(sat.about))
        self.sat_btn.connect("clicked", lambda _b: on_details("sat"))
        head.append(self.sat_btn)
        self.append(head)
        tiles = Gtk.Box(spacing=12, homogeneous=True)
        self.others = {
            "ham": big_tile(BY_ID["ham"].icon, _("Radio amateurs"), _("Conversations in your area"),
                            lambda: on_details("ham"), _(BY_ID["ham"].about)),
            "pmr": big_tile(BY_ID["pmr"].icon, _("CB and PMR"), _("Drivers and walkie-talkies"),
                            lambda: on_details("pmr"), _(BY_ID["pmr"].about)),
            "world": big_tile("lw-globe-symbolic", _("World radio"), _("Stations on short wave"), self.open_world,
                              _("Stations from far away that are on the air now, played by the nearest short-wave "
                                "receiver with a free place"))}
        self.finder_btn = big_tile("system-search-symbolic", _("All receivers"), _("Search by city or name"),
                                   lambda: on_finder(""),
                                   _("Search the public receivers by name or city, or type an address"))
        for tile in (*self.others.values(), self.finder_btn):
            tiles.append(tile)
        self.append(tiles)
        self.connect("map", self._mapped)
        self.connect("unmap", self._unmapped)

    def set_palette(self, palette) -> None:
        for card in self.cards.values():
            card.scene.set_palette(palette)

    # ---------------------------------------------------------------- free places
    def _mapped(self, *_a: object) -> None:
        self._look()
        self._timer = GLib.timeout_add_seconds(LOOK_S, self._look)

    def _unmapped(self, *_a: object) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _look(self) -> bool:
        root = self.get_root()
        if isinstance(root, Gtk.Window) and self.get_mapped() and not root.props.suspended and self.ctx.map_live():
            self.watch.look()
        return GLib.SOURCE_CONTINUE

    def looked_up(self) -> None:
        """The public list has arrived, or the place has changed: there is somebody (else) to ask."""
        self.refresh()
        self._look()

    def stop_waiting(self) -> None:
        self._auto = ""
        self.watch.stop_waiting()
        self.refresh()

    def _place_is_free(self, cat_id: str) -> None:
        self.play(cat_id)
        self._auto, self._auto_at = cat_id, time.monotonic()

    def on_state(self, st: ReceiverState) -> None:
        """The connection changed (window.py)."""
        now = time.monotonic()
        if st.status is ReceiverStatus.CONNECTED:
            self._auto = ""
        elif st.status in (ReceiverStatus.BUSY, ReceiverStatus.ERROR):
            address, since = self._world_at
            if self._world and st.address == address and now - since < SOON_S:
                GLib.idle_add(self._next_world, self._job)       # full, or it ended the visit after a moment
            elif self._auto and st.status is ReceiverStatus.BUSY and now - self._auto_at < SOON_S:
                self.watch.wait(self._auto)           # somebody was faster

    # ---------------------------------------------------------------- pages
    def usb_changed(self) -> None:
        """The user's own receiver was plugged in or out, or its settings changed."""
        self.listen.usb_changed()
        cat = self.watch.waiting
        if cat and (own := self.listen.lists[cat].own()) is not None and self.listen.lists[cat].seat(own) == FREE:
            self.watch.stop_waiting()                # the card promised to play as soon as there is a place
            self._place_is_free(cat)
        self.refresh()

    def refresh(self) -> None:
        self.place.refresh()
        self.antenna.refresh()
        for card in self.cards.values():
            card.refresh()

    def mark(self, cat_id: str) -> None:
        if cat_id in self.cards:
            self.cards[cat_id].mark()

    # ---------------------------------------------------------------- play
    def _with_list(self, go: Callable[[], None]) -> bool:
        """True when the public list is here; else it is downloaded and ``go`` is called, unless a newer click wins."""
        if self.ctx.directory is not None:
            return True
        job, say = self._job, self.listen.panel.note
        say(_("Downloading the public receiver list…"))
        self.listen.show_searching(True)

        def ready(_d) -> None:
            if job == self._job:
                go()

        def failed(exc: BaseException) -> None:
            self.listen.show_searching(False)
            say(_("The list is not available: {error}").format(error=str(exc)[:80]))
        if not self.ctx.load_directory(ready, failed):
            failed(RuntimeError(_("Network access is not available")))
        return False

    def play(self, cat_id: str, field: Airfield | None = None) -> None:
        """Play a place, or (None) whatever is best near here, moving to whichever channel somebody talks on."""
        self.listen.cancel_search()                  # an older click must not start playing later
        stations = self.listen.lists[cat_id]
        own = stations.own(field)                    # needs no list and no internet
        if own is not None and stations.seat(own) == SILENT \
                and (stations.place_state(field) if field is not None else stations.offer().state) == SILENT:
            self.listen.forget_antenna_trouble()     # "Try again", and nobody else can play this place
        if own is not None and stations.seat(own) == FREE or self._with_list(lambda: self.play(cat_id, field)):
            self.listen.select(cat_id)               # its list also follows the voice and marks who talks
            stations.play(field)

    def play_far(self, cat_id: str, r) -> None:
        self.listen.cancel_search()
        self.listen.select(cat_id)
        self.listen.lists[cat_id].play_far(r)

    def open_world(self) -> None:
        WorldDialog(self.play_station, self.play_world, rows=for_place(self.listen.home()[0])).present(self)

    def play_station(self, p: Programme) -> None:
        """One broadcast from the list: retune the short-wave receiver in use, or find one."""
        st = self.ctx.receiver_state
        note = _("{station}, {language}. Weak or silent? Try another station.").format(station=_(p.name), language=language_text(p))
        if st.status is ReceiverStatus.CONNECTED and st.info is not None and st.info.kind == "kiwisdr":
            self.listen.cancel_search()
            self.listen.panel.set_tuning(p.khz, "AM")
            self.listen.panel.note(note)
        else:
            self._find_short_wave(p.khz, note)

    def play_world(self) -> None:
        """A band that carries far at this hour, with the spectrum open."""
        khz, band = DAY if 6 <= time.gmtime().tm_hour < 16 else NIGHT
        self._find_short_wave(khz, _("Short wave, {band}. Click a bright line on the spectrum to hear that station.").format(
            band=band), details=True)

    def _find_short_wave(self, khz: float, note: str, details: bool = False) -> None:
        """The nearest KiwiSDR receivers with a free place, one after another."""
        self.listen.cancel_search()
        if not self._with_list(lambda: self._find_short_wave(khz, note, details)):
            return
        self._wanted = (khz, note)
        home, _place = self.listen.home()
        rows = [(distance_km(*home, r.info.lat, r.info.lon) if home and r.info.lat is not None and r.info.lon is not None
                 else math.inf, i, r) for i, r in enumerate(self.ctx.directory.receivers)
                if r.info.kind == "kiwisdr" and r.connectable]
        self._world = [r for _km, _i, r in sorted(rows, key=lambda x: x[:2])[:WORLD_TRIES]]
        if self._world:
            self._next_world(self._job)
            if details:
                self.on_details("ham")
        else:
            self.listen.panel.note(_("No short-wave receiver has a free place now. Try again in a moment."))

    def _next_world(self, job: int) -> bool:
        if job == self._job and self._world:
            r = self._world.pop(0)
            self._world_at = (self.listen.air._key(r.address), time.monotonic())
            khz, note = self._wanted
            self.listen.panel.set_tuning(khz, "AM", send=False)
            self.listen.panel.connect_to(r)
            self.listen.panel.note(note)
        return GLib.SOURCE_REMOVE

    def cancel(self) -> None:
        """Forget a click that is still waiting for the list, a search for a short-wave receiver, or a free place."""
        self._job += 1
        self._auto, self._world = "", []
        if self.watch.waiting:
            self.watch.stop_waiting()
            self.refresh()
