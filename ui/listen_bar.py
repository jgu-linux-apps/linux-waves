"""WORLD SDR, simple view (v0.0.6): "What do you want to listen to?" tiles, the place you are near, the receivers
nearest to it that can hear the chosen service, and a now-playing bar.

The public list is downloaded when a tile is clicked (as the finder does), a receiver's bands are asked only on Check
(and for the cards of the start page, see seat_watch.py), and a band is switched only on an explicit click."""
from __future__ import annotations

import math
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import _  # noqa: E402
from core.models import PttLink, PttState, PublicReceiver, ReceiverState, ReceiverStatus, VoiceServer  # noqa: E402
from modules.world_sdr import shortwave  # noqa: E402
from modules.world_sdr.usb import is_usb  # noqa: E402
from modules.world_sdr.listen import CATEGORIES, Category, distance_km, fits, matching_bands, search_places  # noqa: E402

from .now_card import NowCard  # noqa: E402
from .place_button import PlaceButton  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

    from .receiver_panel import ReceiverPanel

NEAREST = 6
BUSY = (ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING, ReceiverStatus.CONNECTED)


def _esc(text: str) -> str:
    return GLib.markup_escape_text(text)


def _km(km: float) -> str:
    return _("{km} km").format(km=f"{km:,.0f}".replace(",", " "))


def _friendly(ctx: "AppContext", what: object) -> str:
    """The receiver's name or town instead of its web address, when one of them is known."""
    from modules.world_sdr import world
    text = str(what)
    if is_usb(text):
        return _("My antenna")
    rows = ctx.directory.receivers if ctx.directory is not None else ()
    name = next((r.info.name for r in rows if r.address == text and r.info.name), "")
    return name or world.place_of(text) or text.split("://")[-1].strip("/")


class ListenBar(Gtk.Box):
    def __init__(self, ctx: "AppContext", panel: "ReceiverPanel") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_start=14, margin_end=12)
        self.ctx, self.panel = ctx, panel
        self.cat: Category | None = None
        self._checked: dict[str, tuple] = {}        # address -> (ReceiverInfo or None, error text)
        self.failed_at: dict[str, float] = {}       # receiver key -> when it was last full or silent
        self._talk_page = False
        self.seats: dict[str, tuple[str, float]] = {}      # receiver key -> (free, full or silent, when)
        self._shown_key: tuple = ()
        self._loading = False
        from .station_list import AIR, RAIL, SEA, StationList
        # these tiles list airfields, ports and railway lines, not receivers
        self.lists = {"air": StationList(self, AIR), "sea": StationList(self, SEA),
                      "rail": StationList(self, RAIL)}
        self.air, self.sea = self.lists["air"], self.lists["sea"]

        top = Gtk.Box(spacing=8)
        self.back_btn = Gtk.Button(icon_name="go-previous-symbolic", css_classes=["lw-overlay-btn"],
                                   valign=Gtk.Align.CENTER, tooltip_text=_("Back to the start page"))
        self.back_btn.connect("clicked", lambda _b: self.on_back())
        self.on_back: Callable[[], None] = lambda: None                         # set by the window
        self.on_marks: Callable[[str], None] = lambda _cat: None                # set by the window
        self.on_searched: Callable[[], None] = lambda: None                     # set by the window
        self.on_cancel: Callable[[], None] = lambda: None                       # set by the window
        top.append(self.back_btn)
        top.append(Gtk.Label(label=_("What do you want to listen to?"), xalign=0, hexpand=True,
                             css_classes=["lw-listen-q"]))
        top.append(Gtk.Image(icon_name="find-location-symbolic", css_classes=["lw-label-dim"]))
        top.append(Gtk.Label(label=_("Near:"), css_classes=["lw-label-dim"]))
        self.place_btn = PlaceButton(ctx, self.set_place)
        self.place_entry, self.place_note = self.place_btn.entry, self.place_btn.note
        top.append(self.place_btn)
        self.append(top)

        tiles = Gtk.Box(spacing=6, homogeneous=True)          # v0.0.9: one line each, the list gets the room
        self.tiles: dict[str, Gtk.ToggleButton] = {}
        first = None
        for cat in CATEGORIES:
            v = Gtk.Box(spacing=7, halign=Gtk.Align.CENTER)
            v.append(Gtk.Image(icon_name=cat.icon, pixel_size=18))
            v.append(Gtk.Label(label=_(cat.title), css_classes=["lw-tile-title"], ellipsize=3))
            b = Gtk.ToggleButton(child=v, css_classes=["lw-listen-tile"],
                                 tooltip_text=f"{_(cat.short)}\n{_(cat.about)}")
            if first is None:
                first = b
            else:
                b.set_group(first)
            b.connect("toggled", self._tile_toggled, cat)
            self.tiles[cat.id] = b
            tiles.append(b)
        self.append(tiles)

        self.results_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, visible=False, vexpand=True)
        rhead = Gtk.Box(spacing=8)
        self.results_title = Gtk.Label(xalign=0, hexpand=True, css_classes=["lw-listen-sub"], ellipsize=3)
        rhead.append(self.results_title)
        self.check_all = Gtk.Button(css_classes=["lw-chip"], visible=False)
        self.check_all.connect("clicked", lambda _b: self._check_all())
        rhead.append(self.check_all)
        self.follow = Gtk.CheckButton(label=_("Follow the voice"), active=self.ctx.settings.air_follow, visible=False)
        self.follow.connect("toggled", self._follow_toggled)
        rhead.append(self.follow)
        more = Gtk.Button(label=_("Channels and more…"), css_classes=["lw-chip"],
                          tooltip_text=_("Quick channels, live tower audio, the band switch"))
        more.connect("clicked", lambda _b: self.cat and self.panel.open_category(self.cat))
        rhead.append(more)
        self.results_box.append(rhead)
        self.results = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list", "lw-listen-list"])
        # low minimum for 700 px windows with the spectrum on; it gets all the room there is (window._size_spectrum)
        self.results_box.append(Gtk.ScrolledWindow(child=self.results, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                                   vexpand=True, min_content_height=64))
        self.append(self.results_box)

        # now playing: the window puts this card above the map or the list; the panel's message line is its last row
        self.now = NowCard(self.reconnect, self.disconnect_all)
        self.now_title, self.now_detail, self.now_col = self.now.title, self.now.detail, self.now.col
        self.stop_btn = self.now.stop_btn
        self.on_voice_connect: Callable[[VoiceServer], None] | None = None      # set by the window
        self.on_place: Callable[[], None] | None = None                         # set by the window: the map moves there
        # what Connect goes back to: ("sdr", name) or ("voice", server)
        self._last: tuple[str, object] | None = (("sdr", ctx.settings.sdr_address) if ctx.settings.sdr_address else None)
        self.offer_btn = Gtk.Button(css_classes=["lw-chip"], visible=False, valign=Gtk.Align.CENTER,
                                    tooltip_text=_("Retunes this receiver for every listener, not only for you"))
        self.offer_btn.connect("clicked", lambda _b: self._take_offer())
        self.now.actions.append(self.offer_btn)
        self._update_place()

    # ---------------------------------------------------------------- place
    def home(self) -> tuple[tuple[float, float] | None, str]:
        from .listen_dialog import home_of
        return home_of(self.ctx)

    def antenna(self) -> PublicReceiver | None:
        """The user's own USB receiver, where the chosen place is within its reach."""
        return self.ctx.antenna(self.home()[0])

    def usb_changed(self) -> None:
        """Plugged in or out, or its settings changed: an earlier failure says nothing any more."""
        self.forget_antenna_trouble()
        self.refresh(force=True)

    def forget_antenna_trouble(self) -> None:
        for known in (self.failed_at, self.seats):
            for key in [k for k in known if is_usb(k)]:
                del known[key]

    def _update_place(self) -> None:
        self.place_btn.refresh()

    def set_place(self, text: str) -> bool:
        found = search_places(text, 1) if text.strip() else []
        if not found:
            return False
        self.move_to(found[0].name, found[0].lat, found[0].lon)
        return True

    def move_to(self, name: str, lat: float, lon: float) -> None:
        s = self.ctx.settings
        s.home_place, s.home_lat, s.home_lon = name, lat, lon
        self.ctx.save_settings()
        self._update_place()
        self.refresh(force=True)
        if self.on_place is not None:
            self.on_place()

    # ---------------------------------------------------------------- category and list
    def _tile_toggled(self, b: Gtk.ToggleButton, cat: Category) -> None:
        if not b.get_active():
            return
        self.cat = cat
        self.results_box.set_visible(True)
        if self._stations() is None:                # in a station list Listen itself picks the band
            self._offer_for_category()
        else:
            self.offer_btn.set_visible(False)
        if self.ctx.directory is None and not self._loading:
            self._loading = True
            self.results_title.set_label(_("Downloading the public receiver list…"))

            def done(_d) -> None:
                self._loading = False
                self.refresh(force=True)

            def failed(exc: BaseException) -> None:
                self._loading = False
                if self.antenna() is None:                # it needs no list and no internet
                    self.results_title.set_label(_("The list is not available: {error}").format(error=str(exc)[:80]))
            if self.antenna() is not None:
                self.refresh(force=True)
            if not self.ctx.load_directory(done, failed):
                failed(RuntimeError(_("Network access is not available")))
            return
        self.refresh(force=True)

    def _follow_toggled(self, b: Gtk.CheckButton) -> None:
        self.ctx.settings.air_follow = b.get_active()
        self.ctx.save_settings()

    def on_frame(self, frame) -> None:
        if (lst := self._stations()) is not None:
            lst.on_frame(frame)

    def _stations(self):
        """The tile's station list; None: the tile lists receivers (also where no port or line is known)."""
        lst = self.lists.get(self.cat.id) if self.cat is not None else None
        return lst if lst is not None and (lst is self.air or lst.fields()) else None

    def select(self, cat_id: str) -> None:
        self.tiles[cat_id].set_active(True)

    def candidates(self) -> list[tuple[float, PublicReceiver]]:
        """Nearest receivers that could hear the category: OpenWebRX always (bands unknown until asked), a
        KiwiSDR only when the category has short-wave ranges."""
        d, cat = self.ctx.directory, self.cat
        if cat is None:
            return []
        own = self.antenna()
        mine = [(0.0, own)] if own is not None and matching_bands(own.info, cat) else []
        if d is None:
            return mine
        hf = any(lo < 30e6 for lo, _hi in cat.ranges)
        home, _place = self.home()
        out = []
        for r in d.receivers:
            if r.info.kind == "openwebrx" or (hf and r.info.kind == "kiwisdr" and matching_bands(r.info, cat)):
                if r.info.kind == "kiwisdr" and not r.connectable:
                    continue
                km = (distance_km(*home, r.info.lat, r.info.lon) if home and r.info.lat is not None
                      and r.info.lon is not None else math.inf)
                out.append((km, r))
        out.sort(key=lambda x: x[0])
        # receivers that can hear this come first, then those not asked yet; ones known to have no band
        # for it are left out, so each category shows its own list
        ranked = []
        for km, r in out[:NEAREST * 5]:
            info = self._info(r)
            if info is None:
                ranked.append((1, km, r))
            elif matching_bands(info, cat):
                ranked.append((0, km, r))
        ranked.sort(key=lambda x: (x[0], x[1]))
        return mine + [(km, r) for _rank, km, r in ranked[:NEAREST]]

    def refresh(self, force: bool = False) -> None:
        if self.cat is None:
            return
        st = self.ctx.receiver_state
        key = (self.cat.id, st.status, st.address, st.band_id, st.bookmarks)
        if not force and key == self._shown_key:
            return                    # level updates arrive many times a second: rebuild only on real changes
        self._shown_key = key
        self._update_place()
        while (row := self.results.get_row_at_index(0)) is not None:
            self.results.remove(row)
        _home, place = self.home()
        self.results_title.set_label(_("{category}: receivers nearest to {place}").format(
            category=_(self.cat.title), place=self.ctx.settings.home_place or place or _("you")))
        self.results_title.set_tooltip_text(None)
        stations = self._stations()
        self.follow.set_visible(stations is not None)
        if stations is not None:
            self.follow.set_tooltip_text(_(stations.service.follow_tip))
            self.check_all.set_visible(False)
            self.results_title.set_label(stations.title(self.ctx.settings.home_place or place or _("you")))
            self.results_title.set_tooltip_text(stations.source_note())
            if self.ctx.directory is not None or self.antenna() is not None:
                stations.fill(self.results)
            return
        items = self.candidates()
        unknown = [r for _km_, r in items if self._info(r) is None and r.address not in self._checked]
        self.check_all.set_visible(len(unknown) > 1)
        self.check_all.set_label(_("Check all {n}").format(n=len(unknown)))
        self.check_all.set_tooltip_text(_("Asks each of these {n} receivers once for its bands").format(n=len(unknown)))
        if self.ctx.directory is None and not items:
            return
        if not items:
            self.results.append(Adw.ActionRow(title=_("No receiver for this near you"),
                                              subtitle=_("Set a place, or try another category.")))
        for km, r in items:
            self.results.append(self._row(km, r))

    def _info(self, r: PublicReceiver):
        """What we know about the receiver's bands: the live connection, a Check answer, or the list itself."""
        st = self.ctx.receiver_state
        from modules.world_sdr.router import receiver_key
        try:
            same = st.info is not None and st.status is ReceiverStatus.CONNECTED and \
                receiver_key(r.address) == st.address
        except ValueError:
            same = False
        if same:
            return st.info
        if r.address in self._checked:
            return self._checked[r.address][0]
        return r.info if r.info.kind in ("kiwisdr", "usb") else None

    def _row(self, km: float, r: PublicReceiver) -> Gtk.Widget:
        info = self._info(r)
        error = self._checked.get(r.address, (None, ""))[1]
        parts = [_km(km)] if km != math.inf else []
        fit = matching_bands(info, self.cat) if info is not None else []
        if r.info.kind == "usb":
            parts = [_("your USB receiver: no internet, no queue")]
        elif info is not None:
            parts.append(_("fits: {bands}").format(bands=", ".join(b.name for b in fit)) if fit
                         else _("no band for this"))
        elif error:
            parts.append(error)
        else:
            parts.append(_("bands not checked"))
        row = Adw.ActionRow(title=_esc(r.info.name or r.address), subtitle=_esc(" • ".join(parts)),
                            subtitle_lines=1, title_lines=1)
        st = self.ctx.receiver_state
        connected = info is not None and info is st.info
        if connected:
            # the receiver you are on: is its tuner on a band for this category, or can it be switched to one?
            on_fit = any(b.id == st.band_id for b in fit) if st.band_id else bool(fit)
            if on_fit:
                row.add_suffix(Gtk.Label(label=_("you are listening"), css_classes=["lw-live-tag"],
                                         valign=Gtk.Align.CENTER))
            elif fit and fit[0].id:
                b = Gtk.Button(label=_("Switch to {band}").format(band=fit[0].name), css_classes=["lw-chip"],
                               valign=Gtk.Align.CENTER,
                               tooltip_text=_("Retunes this receiver for every listener, not only for you"))
                b.connect("clicked", lambda _b, bid=fit[0].id: self.panel.switch_band_to(bid))
                row.add_suffix(b)
            else:
                row.add_suffix(Gtk.Label(label=_("connected, other band"), css_classes=["lw-label-dim"],
                                         valign=Gtk.Align.CENTER))
        elif fit:
            b = Gtk.Button(label=_("Listen"), css_classes=["lw-connect-btn"], valign=Gtk.Align.CENTER)
            b.connect("clicked", lambda _b: self._listen(r, fit))
            row.add_suffix(b)
        elif info is None and not error:
            b = Gtk.Button(label=_("Check"), css_classes=["lw-chip"], valign=Gtk.Align.CENTER,
                           tooltip_text=_("Asks this receiver once which bands it has"))
            b.connect("clicked", lambda _b: self._check(r))
            row.add_suffix(b)
        return row

    def _check(self, r: PublicReceiver) -> None:
        if self.ctx.runner is None or r.address in self._checked:
            return
        from modules.world_sdr.openwebrx import probe_status

        def done(info) -> None:
            self._checked[r.address] = (info, "")
            self.refresh(force=True)

        def failed(exc: BaseException) -> None:
            self._checked[r.address] = (None, str(exc)[:60])
            self.refresh(force=True)
        self._checked[r.address] = (None, _("asking…"))
        self.refresh(force=True)
        self.ctx.runner.submit(probe_status(r.address), on_done=done, on_error=failed)

    def _check_all(self) -> None:
        for _km_, r in self.candidates():
            if self._info(r) is None and r.address not in self._checked:
                self._check(r)

    def _listen(self, r: PublicReceiver, fit) -> None:
        if r.info.kind == "openwebrx":
            self.panel.want_band(self.cat, [b.name for b in fit])
        elif (c := next((c for c in self.cat.channels if r.info.min_hz <= c.hz <= r.info.max_hz), None)) is not None:
            self.panel.set_tuning(c.hz / 1000, c.mode, send=False)      # CB on a short-wave receiver: straight to channel 19
        self.panel.connect_to(r)

    # ---------------------------------------------------------------- now playing
    def _show_now(self, **state) -> None:
        self.now.show_state(**state)
        talk = self.ctx.ptt_state.link is PttLink.CONNECTED and self.ctx.receiver_state.status not in BUSY
        self.stop_btn.set_label(_("Disconnect") if talk else _("Stop"))

    def update_voice(self, state: PttState) -> None:
        """The voice server changed: the card follows it unless a web receiver is on (that one wins, it is newer)."""
        if self.ctx.receiver_state.status not in BUSY:
            self._show_voice(state)

    def _show_voice(self, state: PttState) -> None:
        srv = state.server
        talk = state.link is PttLink.CONNECTED and srv is not None
        self.panel.message.set_visible(not talk and not self._talk_page)             # that line is about web receivers
        if talk:
            self._last = ("voice", srv)
            detail = _("{n} online • you are {name}").format(n=state.users_online, name=state.username)
            if state.talking:
                detail = _("talking: {names}").format(names=", ".join(state.talking[:3]))
            title = f"{srv.title} · {state.channel}" if state.channel and state.channel != srv.title else srv.title
            self._show_now(live=True, busy=True, caption=_("Voice server: you can talk here"), title=title, detail=detail)
        elif state.link is PttLink.CONNECTING and srv is not None:
            self._show_now(live=False, busy=True, caption=_("Voice server"), title=_("Connecting to {server}…").format(
                server=srv.title))
        elif self._last is not None:
            kind, what = self._last
            self._show_now(live=False, busy=False, caption=_("Nothing is playing. Last time:"),
                           title=what.title if kind == "voice" else _friendly(self.ctx, what))
        else:
            self._show_now(live=False, busy=False, caption=_("Nothing is playing"),
                           title=_("Pick who to talk to") if self._talk_page else _("Pick what to listen to"),
                           can_connect=False)

    def set_talk_page(self, on: bool) -> None:
        """Nothing is on yet: the bar tells what to do on the page that is open."""
        if on != self._talk_page:
            self._talk_page = on
            if self.ctx.receiver_state.status not in BUSY:
                self._show_voice(self.ctx.ptt_state)

    def cancel_search(self) -> None:
        """A Listen click may still be asking receivers; a later answer must not start playing."""
        self.on_cancel()
        for lst in self.lists.values():
            lst.cancel()

    def show_searching(self, on: bool) -> None:
        """A click is looking for a receiver: say so at once, and offer Stop. Off: back to what really plays."""
        if not on:
            self.on_searched()                    # receivers have answered: the cards know more now
        if self.ctx.receiver_state.status in BUSY or self.ctx.ptt_state.link in (PttLink.CONNECTED, PttLink.CONNECTING):
            return
        if on:
            self._show_now(live=False, busy=True, caption=_("Web receiver"), title=_("Looking for a receiver…"))
        else:
            self._show_voice(self.ctx.ptt_state)

    def show_failed(self, st: ReceiverState) -> None:
        name = st.info.name if st.info is not None and st.info.name else st.address
        self._last = ("sdr", name)
        self._show_now(live=False, busy=False, caption=_("Could not connect"), title=name)
        self.panel.note(st.message)               # why: full, no answer…

    def show_hearing(self, what: tuple[str, str]) -> None:
        """What the station list hears on the channel, a few times a second."""
        self.now.set_hearing(*what)
        if self.cat is not None:
            self.on_marks(self.cat.id)

    def disconnect_all(self) -> None:
        self.cancel_search()
        self.show_searching(False)
        self.panel.note("")                       # not "asking…" after Stop
        if self.ctx.receiver_state.status in BUSY:
            self.ctx.sdr_disconnect()
        if self.ctx.ptt_state.link in (PttLink.CONNECTED, PttLink.CONNECTING):
            self.ctx.ptt_disconnect()

    def reconnect(self) -> None:
        if self._last is None:
            return
        kind, what = self._last
        if kind == "voice":
            if self.on_voice_connect is not None:
                self.on_voice_connect(what)
            return
        # the station that was playing, with its band; else the receiver as it was
        khz = self.ctx.settings.sdr_frequency_khz
        for lst in self.lists.values():
            if lst.resume(khz * 1000):
                return
        self.panel.address.set_text(self.ctx.settings.sdr_address)
        self.ctx.sdr_connect(self.ctx.settings.sdr_address, khz, self.ctx.settings.sdr_mode)

    def offer(self, band_name: str, band_id: str = "") -> None:
        self._offer_id = band_id
        self.offer_btn.set_label(_("Switch to {band}").format(band=band_name))
        self.offer_btn.set_visible(True)

    def _take_offer(self) -> None:
        self.offer_btn.set_visible(False)
        if getattr(self, "_offer_id", ""):
            self.panel.switch_band_to(self._offer_id)
        else:
            self.panel._switch_band()

    def _offer_for_category(self) -> None:
        """A new tile while connected: if the tuner is on a band for something else, offer (never switch)
        the receiver's band for this category."""
        st = self.ctx.receiver_state
        if self.cat is None or st.status is not ReceiverStatus.CONNECTED or st.info is None:
            return
        fit = [b for b in matching_bands(st.info, self.cat) if b.id]
        if not fit or any(b.id == st.band_id for b in fit):
            self.offer_btn.set_visible(False)
            return
        self.offer(fit[0].name, fit[0].id)

    def update(self, st: ReceiverState) -> None:
        live = st.status is ReceiverStatus.CONNECTED and st.info is not None
        busy = st.status in BUSY
        if not live:
            self.offer_btn.set_visible(False)
        self.panel.message.set_visible(True)
        if not live or self._stations() is None or all(
                abs(hz - st.frequency_khz * 1000) > 1000 for hz in self._stations().frequencies()):
            self.now.set_hearing("", "")
        if live:
            cat_id, station = next(((c, n) for c, lst in self.lists.items() if (n := lst.name_at(st))), ("", ""))
            name = station or st.band_name or st.info.name or st.address
            lo, hi = ((st.band_lo_hz, st.band_hi_hz) if st.band_hi_hz > st.band_lo_hz
                      else (st.info.min_hz, st.info.max_hz))
            cats = [_(c.title) for c in CATEGORIES if (c.id == cat_id if cat_id else fits(lo, hi, c))]
            from .world_dialog import for_place
            radio = (shortwave.at(st.frequency_khz, datetime.now(timezone.utc), for_place(self.home()[0]))
                     if not station and st.info.kind == "kiwisdr" and st.mode in ("AM", "AMN") else None)
            if radio is not None:                     # by the schedule: the app does not recognise voices
                name = f"{_('World radio')} · {_(radio.name)}"
            elif cats:
                name = f"{' / '.join(cats)} · {name}"
            level = (f" · {st.rssi_db:.0f} dB" if st.rssi_db is not None else
                     f" · {st.rssi_dbm:.0f} dBm" if st.rssi_dbm is not None else "")
            detail = f"{st.frequency_khz / 1000:.4f} MHz {st.mode}{level}"
            self._last = ("sdr", name)
            self._show_now(live=True, busy=True, caption=_("Now playing"), title=name, detail=detail)
        elif busy:
            self._show_now(live=False, busy=True, caption=_("Web receiver"), title=_("Connecting…"))
        elif st.status in (ReceiverStatus.ERROR, ReceiverStatus.BUSY) and \
                self.ctx.ptt_state.link not in (PttLink.CONNECTED, PttLink.CONNECTING):
            self.show_failed(st)
        else:
            self._show_voice(self.ctx.ptt_state)
        if self.offer_btn.get_visible() and st.band_name and st.band_name in self.offer_btn.get_label():
            self.offer_btn.set_visible(False)
        # tiles: green when the connected receiver's band covers the service
        if live and st.band_hi_hz > st.band_lo_hz:
            lo, hi = st.band_lo_hz, st.band_hi_hz
        elif live:
            lo, hi = st.info.min_hz, st.info.max_hz
        else:
            lo = hi = 0.0
        for cat in CATEGORIES:
            (self.tiles[cat.id].add_css_class if fits(lo, hi, cat) else self.tiles[cat.id].remove_css_class)("on")
        for lst in self.lists.values():
            lst.update(st)
        self.refresh()
