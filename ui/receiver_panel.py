"""WORLD SDR: connect to one web receiver the user enters (KiwiSDR 0–30 MHz or OpenWebRX VHF/UHF), tune it and
see the connection state. An OpenWebRX receiver has one tuner for everybody: switching its band is a separate,
explicit action here."""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import _  # noqa: E402
from core.models import MAX_RECEIVER_KHZ, RECEIVER_MODES, ReceiverState, ReceiverStatus  # noqa: E402
from modules.world_sdr.smeter import s_meter_dbm  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

# Hand-picked shortcuts the user clicks; nothing is tuned or scanned automatically.
NOTE_S = 8.0
BANDS = (("MW", 999.0, "AM"), ("49 m", 6070.0, "AM"), ("41 m", 7300.0, "AM"), ("40 m", 7074.0, "USB"),
         ("31 m", 9500.0, "AM"), ("25 m", 11800.0, "AM"), ("20 m", 14200.0, "USB"))

STATUS_CLASS = {ReceiverStatus.DISCONNECTED: "off", ReceiverStatus.CHECKING: "wait",
                ReceiverStatus.CONNECTING: "wait", ReceiverStatus.CONNECTED: "on",
                ReceiverStatus.BUSY: "warn", ReceiverStatus.ERROR: "err"}


def status_title(status: ReceiverStatus) -> str:
    return {ReceiverStatus.DISCONNECTED: _("DISCONNECTED"), ReceiverStatus.CHECKING: _("CHECKING"),
            ReceiverStatus.CONNECTING: _("CONNECTING"), ReceiverStatus.CONNECTED: _("CONNECTED"),
            ReceiverStatus.BUSY: _("RECEIVER BUSY"), ReceiverStatus.ERROR: _("ERROR")}[status]


class ReceiverPanel(Gtk.Box):
    def __init__(self, ctx: "AppContext", on_saved: Callable[[], None] | None = None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=["lw-panel", "lw-receiver"])
        self.ctx = ctx
        self._on_saved = on_saved
        self._updating = False
        self._tune_source = 0
        self._note_at: tuple = ()
        self.on_find: Callable[[], None] = lambda: None
        self._note_until = 0.0
        s = ctx.settings

        head = Gtk.Box(spacing=10, margin_start=14, margin_end=12, margin_top=10)
        head.append(Gtk.Image(icon_name="lw-tower-symbolic", css_classes=["lw-ctrl-icon"]))
        self.title = Gtk.Label(label=_("WEB SDR RECEIVER"), xalign=0, css_classes=["lw-panel-title"])
        head.append(self.title)
        self.live_tag = live = Gtk.Label(label=_("REAL AUDIO"), css_classes=["lw-live-tag"], valign=Gtk.Align.CENTER,
                         tooltip_text=_("Audio comes from a real receiver somewhere in the world."))
        head.append(live)
        head.append(Gtk.Box(hexpand=True))
        self.status_dot = Gtk.Box(css_classes=["lw-dot", "lw-rx-dot", "off"], valign=Gtk.Align.CENTER)
        head.append(self.status_dot)
        self.status_title = Gtk.Label(label=status_title(ReceiverStatus.DISCONNECTED),
                                      css_classes=["lw-rx-status", "off"])
        head.append(self.status_title)
        self.append(head)

        row = Gtk.Box(spacing=8, margin_start=14, margin_end=12)
        self.address = Gtk.Entry(hexpand=True, text=s.sdr_address, css_classes=["lw-search"],
                                 placeholder_text=_("Receiver address, e.g. myradio.example.org:8073 or https://sdr.example.org/"),
                                 tooltip_text=_("Type the address of one KiwiSDR or OpenWebRX receiver. Linux Waves "
                                                "never searches or scans receivers on its own."))
        self.address.set_input_purpose(Gtk.InputPurpose.URL)
        self.address.connect("activate", lambda *_a: self._connect_clicked())
        row.append(self.address)
        self.find_btn = Gtk.Button(icon_name="system-search-symbolic", css_classes=["lw-overlay-btn"],
                                   tooltip_text=_("Find a public receiver (KiwiSDR, OpenWebRX)"))
        self.find_btn.connect("clicked", lambda *_a: self.open_finder())
        row.append(self.find_btn)
        self.saved_btn = Gtk.MenuButton(icon_name="starred-symbolic", css_classes=["lw-overlay-btn"],
                                        tooltip_text=_("Saved receivers"))
        self.saved_pop = Gtk.Popover(css_classes=["lw-station-pop"])
        self.saved_btn.set_popover(self.saved_pop)
        self.saved_pop.connect("show", lambda *_a: self._fill_saved())
        row.append(self.saved_btn)
        self.save_btn = Gtk.Button(icon_name="list-add-symbolic", css_classes=["lw-overlay-btn"],
                                   tooltip_text=_("Save this receiver"))
        self.save_btn.connect("clicked", lambda *_a: self._save())
        row.append(self.save_btn)
        self.connect_btn = Gtk.Button(label=_("Connect"), css_classes=["lw-connect-btn"])
        self.connect_btn.connect("clicked", lambda *_a: self._connect_clicked())
        row.append(self.connect_btn)
        self.append(row)

        self.message = Gtk.Label(xalign=0, css_classes=["lw-rx-message"], wrap=True, margin_start=14,
                                 margin_end=12, label=_("Choose a station on the list or a receiver on the map."))
        self.append(self.message)

        tune = Gtk.Box(spacing=8, margin_start=14, margin_end=12)
        tune.append(Gtk.Label(label=_("FREQUENCY"), css_classes=["lw-caps"]))
        adj = Gtk.Adjustment(value=s.sdr_frequency_khz, lower=0, upper=MAX_RECEIVER_KHZ, step_increment=1,
                             page_increment=5)
        self.freq = Gtk.SpinButton(adjustment=adj, digits=2, numeric=True, css_classes=["lw-freq"],
                                   width_chars=10, tooltip_text=_("Frequency in kHz (KiwiSDR 0–30000; OpenWebRX: "
                                                                  "inside the band its tuner is on)"))
        self.freq.connect("value-changed", self._tune_changed)
        tune.append(self.freq)
        tune.append(Gtk.Label(label=_("kHz"), css_classes=["lw-label-dim"]))
        self.mode_buttons: dict[str, Gtk.ToggleButton] = {}
        first = None
        modes = Gtk.Box(spacing=4, margin_start=8)
        for m in RECEIVER_MODES:
            b = Gtk.ToggleButton(label=m, css_classes=["lw-chip"], valign=Gtk.Align.CENTER,
                                 tooltip_text=_("{mode} demodulation").format(mode=m))
            if first is None:
                first = b
            else:
                b.set_group(first)
            b.connect("toggled", self._mode_toggled, m)
            self.mode_buttons[m] = b
            modes.append(b)
        tune.append(modes)
        tune.append(Gtk.Box(hexpand=True))
        self.rssi = Gtk.Label(label="— dBm", css_classes=["lw-rssi"], width_chars=14, xalign=1)  # i18n: ignore
        tune.append(self.rssi)
        self.append(tune)

        # OpenWebRX: the receiver's own bands; switching retunes it for every listener, so it takes a click
        self.band_row = Gtk.Box(spacing=8, margin_start=14, margin_end=12, visible=False)
        self.band_row.append(Gtk.Label(label=_("RECEIVER BAND"), css_classes=["lw-caps"]))
        self.band_list = Gtk.StringList()
        self.band_drop = Gtk.DropDown(model=self.band_list, hexpand=True,
                                      tooltip_text=_("Bands its owner set up. The tuner is on one band at a time."))
        self.band_row.append(self.band_drop)
        self.band_btn = Gtk.Button(label=_("Switch band"), css_classes=["lw-chip"],
                                   tooltip_text=_("Retunes this receiver for every listener, not only for you"))
        self.band_btn.connect("clicked", lambda *_a: self._switch_band())
        self.band_row.append(self.band_btn)
        self.append(self.band_row)
        self._band_ids: list[str] = []
        self._shown_band = ""
        self._notice_open = False
        self._want: tuple | None = None          # (category, band names) chosen in WHAT TO LISTEN TO

        bands = Gtk.Box(spacing=4, margin_start=14, margin_end=12, margin_bottom=10)
        self.hf_bands = Gtk.Box(spacing=4)
        bands.append(self.hf_bands)
        self.hf_bands.append(Gtk.Label(label=_("BANDS"), css_classes=["lw-caps"], margin_end=4))
        for label, khz, mode in BANDS:
            b = Gtk.Button(label=label, css_classes=["lw-chip"],
                           tooltip_text=_("Tune to {khz:.0f} kHz {mode}").format(khz=khz, mode=mode))
            b.connect("clicked", lambda _b, k=khz, m=mode: self.set_tuning(k, m, send=True))
            self.hf_bands.append(b)
        bands.append(Gtk.Box(hexpand=True))
        self.spectrum_note = Gtk.Label(label=_("Real spectrum appears below once connected"),
                                       css_classes=["lw-note"])
        bands.append(self.spectrum_note)
        self.append(bands)

        # Simple view first (what to listen to, near where, now playing); the manual controls fold away
        from .listen_bar import ListenBar
        self.listen = ListenBar(ctx, self)
        self.category_buttons = self.listen.tiles
        advanced = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=6)
        for w in (row, tune, self.band_row, bands):
            self.remove(w)
            advanced.append(w)
        self.remove(self.message)
        self.listen.now.mid.append(self.message)
        self.message.set_wrap(False)                 # one line in the now-playing bar; full text on hover
        self.message.set_ellipsize(3)
        self.message.connect("notify::label", lambda m, _p: m.set_tooltip_text(m.get_label()))
        self.message.set_margin_start(0)
        self.message.set_margin_end(0)
        self.insert_child_after(self.listen, head)
        head.set_visible(False)                      # v0.0.9: the now-playing card says all this, larger
        self.listen.set_margin_top(12)
        self.listen.set_vexpand(True)
        self.advanced = Gtk.Expander(child=advanced, margin_start=14, margin_end=12, margin_bottom=10,
                                     expanded=ctx.settings.sdr_advanced, css_classes=["lw-advanced"])
        self.advanced.set_label_widget(Gtk.Label(label=_("Advanced: address, frequency, mode, receiver band"),
                                                 css_classes=["lw-label-dim"]))
        self.advanced.connect("notify::expanded", self._advanced_toggled)
        self.append(self.advanced)

        self.mode_buttons.get(s.sdr_mode, self.mode_buttons["AM"]).set_active(True)
        self.update(ctx.receiver_state)
        if ctx.receiver is None:
            self.connect_btn.set_sensitive(False)
            self.message.set_label(_("Audio output is not available (GStreamer missing)."))

    def _advanced_toggled(self, *_a: object) -> None:
        self.ctx.settings.sdr_advanced = self.advanced.get_expanded()
        self.ctx.save_settings()

    # ---------------------------------------------------------------- actions
    @property
    def mode(self) -> str:
        return next((m for m, b in self.mode_buttons.items() if b.get_active()), "AM")

    def _busy(self) -> bool:
        return self.ctx.receiver_state.status in (ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING,
                                                  ReceiverStatus.CONNECTED)

    def _connect_clicked(self) -> None:
        if self._busy():
            self.ctx.sdr_disconnect()
            return
        address = self.address.get_text().strip()
        self.ctx.sdr_connect(address, self.freq.get_value(), self.mode)
        self.ctx.save_settings()

    def open_finder(self) -> None:
        self.on_find()                             # the FIND tab (set by the window)

    def connect_to(self, rx) -> None:
        """Connect to a receiver chosen in the finder or on the map (PublicReceiver)."""
        if rx.info.kind == "websdr":              # a full receiver is left to say so itself (BUSY)
            self.message.set_label(_("Linux Waves cannot play this receiver; open it in a web browser."))
            return
        self.address.set_text(rx.address)          # open() replaces any current connection itself
        khz = self.freq.get_value()
        if rx.info.max_hz > rx.info.min_hz and not rx.info.min_hz <= khz * 1000 <= rx.info.max_hz:
            khz = min(max(khz, rx.info.min_hz / 1000), rx.info.max_hz / 1000)
            self.set_tuning(khz, self.mode, send=False)
        self.ctx.sdr_connect(rx.address, khz, self.mode)
        self.ctx.save_settings()

    def _save(self) -> None:
        address = self.address.get_text().strip()
        if not address:
            return
        from modules.world_sdr.router import receiver_key
        try:
            addr = receiver_key(address)
        except ValueError as exc:
            self.message.set_label(str(exc))
            return
        info = self.ctx.receiver_state.info if self.ctx.receiver_state.address == addr else None
        self.ctx.save_receiver(addr, info.name if info else "")
        self.message.set_label(_("Saved: {address}").format(address=addr))
        if self._on_saved:
            self._on_saved()

    def _fill_saved(self) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_top=6, margin_bottom=6,
                      margin_start=6, margin_end=6)
        saved = self.ctx.userdata.receivers
        if not saved:
            box.append(Gtk.Label(label=_("No saved receivers yet.\nType an address and press +."),
                                 css_classes=["lw-label-dim"], justify=Gtk.Justification.CENTER))
        for rx in saved:
            row = Gtk.Box(spacing=6)
            pick = Gtk.Button(css_classes=["flat"], hexpand=True)
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            col.append(Gtk.Label(label=rx.name or rx.address, xalign=0, css_classes=["lw-row-name"],
                                 ellipsize=3, max_width_chars=34))
            col.append(Gtk.Label(label=f"{rx.address} • {rx.frequency_khz:.2f} kHz {rx.mode}", xalign=0,
                                 ellipsize=3, max_width_chars=40,
                                 css_classes=["lw-label-dim"]))
            pick.set_child(col)
            pick.connect("clicked", lambda _b, r=rx: self._pick(r))
            row.append(pick)
            forget = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["flat"],
                                tooltip_text=_("Forget this receiver"))
            forget.connect("clicked", lambda _b, a=rx.address: self._forget(a))
            row.append(forget)
            box.append(row)
        self.saved_pop.set_child(box)

    def _pick(self, rx) -> None:
        self.saved_pop.popdown()
        self.address.set_text(rx.address)
        self.set_tuning(rx.frequency_khz, rx.mode, send=False)

    def _forget(self, address: str) -> None:
        self.ctx.forget_receiver(address)
        self._fill_saved()

    def set_tuning(self, khz: float, mode: str, send: bool = True) -> None:
        self._updating = True
        self.freq.set_value(khz)
        if mode in self.mode_buttons:
            self.mode_buttons[mode].set_active(True)
        self._updating = False
        if send:
            self._send_tune()

    def _tune_changed(self, *_a: object) -> None:
        if self._updating:
            return
        # typing or spinning sends one command after a short pause, not one per digit
        if self._tune_source:
            GLib.source_remove(self._tune_source)
        self._tune_source = GLib.timeout_add(250, self._send_tune_idle)

    def _send_tune_idle(self) -> bool:
        self._tune_source = 0
        self._send_tune()
        return GLib.SOURCE_REMOVE

    def _mode_toggled(self, b: Gtk.ToggleButton, _mode: str) -> None:
        if b.get_active() and not self._updating:
            self._send_tune()

    def _send_tune(self) -> None:
        if self.ctx.receiver_state.status is not ReceiverStatus.CONNECTED:
            # nothing to retune: keep the choice for the next Connect (a tuner that is not open has no range)
            self.ctx.settings.sdr_frequency_khz, self.ctx.settings.sdr_mode = self.freq.get_value(), self.mode
            return
        self.ctx.sdr_tune(self.freq.get_value(), self.mode,
                          on_error=lambda e: self.message.set_label(str(e)))

    # ---------------------------------------------------------------- state
    def note(self, text: str) -> None:
        """A message about the last click. Level updates come five times a second and must not wipe it at once."""
        st = self.ctx.receiver_state
        self._note_at, self._note_until = (st.status, st.address, st.band_id, st.frequency_khz), time.monotonic() + NOTE_S
        self.message.set_label(text)

    def update(self, st: ReceiverState) -> None:
        cls = STATUS_CLASS[st.status]
        for c in ("off", "wait", "on", "warn", "err"):
            self.status_dot.remove_css_class(c)
            self.status_title.remove_css_class(c)
        self.status_dot.add_css_class(cls)
        self.status_title.add_css_class(cls)
        self.status_title.set_label(status_title(st.status))
        busy = st.status in (ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING, ReceiverStatus.CONNECTED)
        self.connect_btn.set_label(_("Disconnect") if busy else _("Connect"))
        if busy:
            self.connect_btn.add_css_class("on")
        else:
            self.connect_btn.remove_css_class("on")
        self.address.set_sensitive(not busy)
        self.find_btn.set_sensitive(not busy)
        parts = [st.message] if st.message else []
        if st.info is not None:
            details = [x for x in (st.info.antenna if st.info.kind == "usb" else st.info.name, st.info.location) if x]
            # OpenWebRX tells how many listen only after connecting; until then 0 would read as "all free"
            if st.info.users_max and (st.info.kind != "openwebrx" or st.status is ReceiverStatus.CONNECTED):
                details.append(_("users {n}/{m}").format(n=st.info.users, m=st.info.users_max))
            if details:
                parts.append(" • ".join(details))
        where = (st.status, st.address, st.band_id, st.frequency_khz)
        if where != self._note_at:
            self._note_until = 0.0                   # something happened: the note has done its job
        if parts and time.monotonic() >= self._note_until:
            self.message.set_label(" — ".join(parts))
        if st.status is ReceiverStatus.CONNECTED and st.rssi_dbm is not None:
            _lvl, s_label = s_meter_dbm(st.rssi_dbm)
            self.rssi.set_label(f"{st.rssi_dbm:.0f} dBm · {s_label}")
        elif st.status is ReceiverStatus.CONNECTED and st.rssi_db is not None:
            # OpenWebRX levels are relative to the receiver's full scale: no dBm, no S units
            self.rssi.set_label(_("{db:.0f} dB (relative)").format(db=st.rssi_db))
        else:
            self.rssi.set_label("— dBm")
        self._update_kind(st)
        self.listen.update(st)
        self._update_categories(st)
        self._maybe_listen_notice(st)
        if st.status is ReceiverStatus.CONNECTED and st.frequency_khz and \
                abs(st.frequency_khz - self.freq.get_value()) > 0.001:
            self.set_tuning(st.frequency_khz, st.mode, send=False)

    # ---------------------------------------------------------------- OpenWebRX bands
    def _kind(self, st: ReceiverState) -> str:
        return st.info.kind if st.info is not None else ""

    def _update_kind(self, st: ReceiverState) -> None:
        kind = self._kind(st)
        live = st.status in (ReceiverStatus.CONNECTING, ReceiverStatus.CONNECTED)
        self.title.set_label(_("MY ANTENNA") if kind == "usb" and live else _("OPENWEBRX RECEIVER") if kind == "openwebrx" and live else
                             _("KIWISDR RECEIVER") if kind == "kiwisdr" and live else _("WEB SDR RECEIVER"))
        self.hf_bands.set_visible(kind not in ("openwebrx", "usb") or not live)
        modes = getattr(self.ctx.receiver, "modes", RECEIVER_MODES) if live else RECEIVER_MODES
        for m, b in self.mode_buttons.items():
            b.set_sensitive(m in modes)
        bands = st.info.bands if st.info is not None and kind == "openwebrx" else ()
        ids = [b.id for b in bands if b.id]
        show = live and kind == "openwebrx" and bool(ids)
        self.band_row.set_visible(show)
        if not show:
            return
        if ids != self._band_ids:
            self._band_ids = ids
            self._shown_band = ""
            labels = []
            for b in bands:
                if not b.id:
                    continue
                span = (f" — {b.start_hz / 1e6:.3f}–{b.stop_hz / 1e6:.3f} MHz" if b.stop_hz > b.start_hz else "")
                labels.append(b.name + span)
            self.band_list.splice(0, self.band_list.get_n_items(), labels)
        if st.band_id in self._band_ids and st.band_id != self._shown_band:
            # follow the receiver only when its band changes: a band the user picked stays picked
            self._shown_band = st.band_id
            self.band_drop.set_selected(self._band_ids.index(st.band_id))
        self.band_btn.set_sensitive(st.status is ReceiverStatus.CONNECTED)
        if st.band_lo_hz < st.band_hi_hz:
            self.band_drop.set_tooltip_text(_("Now on: {name} ({lo:.3f}–{hi:.3f} MHz). The tuner is on one band at "
                                              "a time.").format(name=st.band_name or "?", lo=st.band_lo_hz / 1e6,
                                                                hi=st.band_hi_hz / 1e6))

    def _maybe_listen_notice(self, st: ReceiverState) -> None:
        """Once: what the law allows when a VHF/UHF receiver lets you hear aircraft, ships, trains, services."""
        if (self._notice_open or self.ctx.settings.listen_notice_ack or self._kind(st) not in ("openwebrx", "usb")
                or st.status is not ReceiverStatus.CONNECTED):
            return
        self._notice_open = True
        d = Adw.AlertDialog(
            heading=_("Listening is allowed, passing it on is not"),
            body=_("VHF/UHF receivers let you hear air traffic control, ships, railway dispatchers, taxis and other "
                   "services. Their messages are not meant for you.\n\nIn Poland (Prawo komunikacji "
                   "elektronicznej, secrecy of communications) you may listen, but you must keep what you hear to "
                   "yourself: do not record it, publish it, pass it on or use it. Other countries have similar "
                   "rules.\n\nLinux Waves does not record anything. This is not legal advice."))
        d.add_response("ok", _("I understand"))
        d.set_default_response("ok")

        def done(_d, _r):
            self._notice_open = False
            self.ctx.settings.listen_notice_ack = True
            self.ctx.save_settings()
        d.connect("response", done)
        d.present(self.get_root())

    def open_category(self, cat) -> None:
        from .listen_dialog import ListenDialog
        ListenDialog(self.ctx, self, cat).present(self)

    def want_band(self, cat, names: list[str]) -> None:
        """After connecting from WHAT TO LISTEN TO: offer (not switch) the receiver band that fits."""
        self._want = (cat, list(names))

    def switch_band_to(self, band_id: str) -> None:
        if band_id in self._band_ids:
            self.band_drop.set_selected(self._band_ids.index(band_id))
            self._switch_band()

    def _update_categories(self, st: ReceiverState) -> None:
        if self._want is None:
            return
        if st.status in (ReceiverStatus.ERROR, ReceiverStatus.BUSY, ReceiverStatus.DISCONNECTED):
            self._want = None
            return
        if st.status is not ReceiverStatus.CONNECTED or not self._band_ids or st.info is None:
            return
        cat, names = self._want
        self._want = None
        if st.band_name in names:
            return                                   # already on a band that fits
        ids = {b.name: b.id for b in st.info.bands if b.id}
        target = next((ids[n] for n in names if n in ids), "")
        if target:
            self.band_drop.set_selected(self._band_ids.index(target))
            self.listen.offer(self.band_list.get_string(self._band_ids.index(target)).split(" — ")[0])
            self.message.set_label(_("Band “{band}” fits {category}. Switching retunes this receiver for "
                                     "every listener, so it is your choice.").format(band=self.band_list.get_string(
                                         self._band_ids.index(target)).split(" — ")[0], category=_(cat.title)))

    def _switch_band(self) -> None:
        i = self.band_drop.get_selected()
        if not 0 <= i < len(self._band_ids) or self.ctx.receiver is None or self.ctx.runner is None:
            return
        band_id = self._band_ids[i]
        if band_id == self.ctx.receiver_state.band_id:
            return
        select = getattr(self.ctx.receiver, "select_band", None)
        if select is None:
            return
        self.message.set_label(_("Switching the receiver band (for every listener)…"))
        # a marine band starts on channel 16, not wherever the owner or the band's centre happens to be
        from modules.world_sdr.listen import categories_for
        band = next((b for b in self.ctx.receiver_state.info.bands if b.id == band_id), None) \
            if self.ctx.receiver_state.info is not None else None
        sea = band is not None and any(c.id == "sea" for c in categories_for(band.start_hz, band.stop_hz)) \
            and band.start_hz <= 156.8e6 <= band.stop_hz
        self.ctx.runner.submit(select(band_id, 156800.0, "FM") if sea else select(band_id), on_error=lambda e: self.message.set_label(str(e)))
