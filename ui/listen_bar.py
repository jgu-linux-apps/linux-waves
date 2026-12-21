"""WORLD SDR, simple view (v0.0.6): "What do you want to listen to?" tiles, the place you are near, the receivers
nearest to it that can hear the chosen service, and a now-playing bar.

Nothing here contacts a receiver on its own: the public list is downloaded when a tile is clicked (as the
finder does), a receiver's bands are asked only on Check, and a band is switched only on an explicit click."""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import _  # noqa: E402
from core.models import PttLink, PttState, PublicReceiver, ReceiverState, ReceiverStatus, VoiceServer  # noqa: E402
from modules.world_sdr.listen import CATEGORIES, Category, distance_km, fits, matching_bands, search_places  # noqa: E402

from .now_card import NowCard  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

    from .receiver_panel import ReceiverPanel

NEAREST = 6
BUSY = (ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING, ReceiverStatus.CONNECTED)


def _esc(text: str) -> str:
    return GLib.markup_escape_text(text)


def _km(km: float) -> str:
    return _("{km} km").format(km=f"{km:,.0f}".replace(",", " "))


class ListenBar(Gtk.Box):
    def __init__(self, ctx: "AppContext", panel: "ReceiverPanel") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_start=14, margin_end=12)
        self.ctx, self.panel = ctx, panel
        self.cat: Category | None = None
        self._checked: dict[str, tuple] = {}        # address -> (ReceiverInfo or None, error text)
        self._shown_key: tuple = ()
        self._loading = False
        from .station_list import AIR, RAIL, SEA, StationList
        # these tiles list airfields, ports and railway lines, not receivers
        self.lists = {"air": StationList(self, AIR), "sea": StationList(self, SEA),
                      "rail": StationList(self, RAIL)}
        self.air, self.sea = self.lists["air"], self.lists["sea"]

        top = Gtk.Box(spacing=8)
        top.append(Gtk.Label(label=_("What do you want to listen to?"), xalign=0, hexpand=True,
                             css_classes=["lw-listen-q"]))
        top.append(Gtk.Image(icon_name="find-location-symbolic", css_classes=["lw-label-dim"]))
        top.append(Gtk.Label(label=_("Near:"), css_classes=["lw-label-dim"]))
        self.place_btn = Gtk.MenuButton(css_classes=["lw-chip"], tooltip_text=_("Where you are: receivers are "
                                                                                "listed from the nearest"))
        pop = Gtk.Popover()
        pbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8, margin_bottom=8,
                       margin_start=8, margin_end=8)
        self.place_entry = Gtk.Entry(placeholder_text=_("your city or airport (Enter)"), width_chars=26)
        self.place_entry.connect("activate", lambda e: self.set_place(e.get_text()))
        pbox.append(self.place_entry)
        self.place_note = Gtk.Label(css_classes=["lw-label-dim"], xalign=0, wrap=True, max_width_chars=34,
                                    label=_("A bigger city nearby works too: for Gdynia or Sopot type Gdańsk."))
        pbox.append(self.place_note)
        pop.set_child(pbox)
        self.place_btn.set_popover(pop)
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
        # at least two rows; dragging the line under the panel down gives the list more room
        self.results_box.append(Gtk.ScrolledWindow(child=self.results, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                                   vexpand=True, min_content_height=160))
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

    def _update_place(self) -> None:
        _home, place = self.home()
        self.place_btn.set_label(self.ctx.settings.home_place or _("set your place"))
        self.place_entry.set_text(self.ctx.settings.home_place)
        if not self.ctx.settings.home_place and place:
            self.place_btn.set_tooltip_text(_("Now: {place}").format(place=place))

    def set_place(self, text: str) -> bool:
        found = search_places(text, 1) if text.strip() else []
        if not found:
            self.place_note.set_label(_("not found – try a bigger city nearby or an airport code (GDN)"))
            return False
        s = self.ctx.settings
        s.home_place, s.home_lat, s.home_lon = found[0].name, found[0].lat, found[0].lon
        self.ctx.save_settings()
        self.place_btn.popdown()
        self._update_place()
        self.refresh(force=True)
        if self.on_place is not None:
            self.on_place()
        return True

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
                self.results_title.set_label(_("The list is not available: {error}").format(error=str(exc)[:80]))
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
        if d is None or cat is None:
            return []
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
        return [(km, r) for _rank, km, r in ranked[:NEAREST]]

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
            if self.ctx.directory is not None:
                stations.fill(self.results)
            return
        items = self.candidates()
        unknown = [r for _km_, r in items if self._info(r) is None and r.address not in self._checked]
        self.check_all.set_visible(len(unknown) > 1)
        self.check_all.set_label(_("Check all {n}").format(n=len(unknown)))
        self.check_all.set_tooltip_text(_("Asks each of these {n} receivers once for its bands").format(n=len(unknown)))
        if self.ctx.directory is None:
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
        return r.info if r.info.kind == "kiwisdr" else None

    def _row(self, km: float, r: PublicReceiver) -> Gtk.Widget:
        info = self._info(r)
        error = self._checked.get(r.address, (None, ""))[1]
        parts = [_km(km)] if km != math.inf else []
        fit = matching_bands(info, self.cat) if info is not None else []
        if info is not None:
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
        self.panel.connect_to(r)

    # ---------------------------------------------------------------- now playing
    def _show_now(self, **state) -> None:
        self.now.show_state(**state)

    def update_voice(self, state: PttState) -> None:
        """The voice server changed: the card follows it unless a web receiver is on (that one wins, it is newer)."""
        if self.ctx.receiver_state.status not in BUSY:
            self._show_voice(state)

    def _show_voice(self, state: PttState) -> None:
        srv = state.server
        talk = state.link is PttLink.CONNECTED and srv is not None
        self.panel.message.set_visible(not talk)             # that line is about web receivers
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
                           title=what.title if kind == "voice" else str(what))
        else:
            self._show_now(live=False, busy=False, caption=_("Nothing is playing"),
                           title=_("Pick what to listen to"), can_connect=False)

    def cancel_search(self) -> None:
        """A Listen click may still be asking receivers; a later answer must not start playing."""
        for lst in self.lists.values():
            lst.cancel()

    def disconnect_all(self) -> None:
        self.cancel_search()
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
        if live:
            station = next((n for lst in self.lists.values() if (n := lst.name_at(st))), "")
            name = station or st.band_name or st.info.name or st.address
            lo, hi = ((st.band_lo_hz, st.band_hi_hz) if st.band_hi_hz > st.band_lo_hz
                      else (st.info.min_hz, st.info.max_hz))
            cats = [_(c.title) for c in CATEGORIES if fits(lo, hi, c)]
            if cats:
                name = f"{' / '.join(cats)} · {name}"
            level = (f" · {st.rssi_db:.0f} dB" if st.rssi_db is not None else
                     f" · {st.rssi_dbm:.0f} dBm" if st.rssi_dbm is not None else "")
            detail = f"{st.frequency_khz / 1000:.4f} MHz {st.mode}{level}"
            self._last = ("sdr", name)
            self._show_now(live=True, busy=True, caption=_("Now playing"), title=name, detail=detail)
        elif busy:
            self._show_now(live=False, busy=True, caption=_("Web receiver"), title=_("Connecting…"))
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
