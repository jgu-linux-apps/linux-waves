"""Airports, Ports and Railway tiles (v0.0.8): airfields or ports near the user, their frequencies and one Listen button.

Listen finds a nearby OpenWebRX receiver that has the frequency (asking each candidate once for its bands),
connects, moves its tuner to the right band and tunes. The tuner is shared: when other people are listening the
user is asked first. "Talking now" and hopping between frequencies come from the receiver's real spectrum."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import ReceiverBand, ReceiverState, ReceiverStatus, SpectrumFrame  # noqa: E402
from modules.world_sdr import airfields, ports, railways  # noqa: E402
from modules.world_sdr.airfields import CONTINUOUS, AirChannel, Airfield, Follower, band_for, receivers_for  # noqa: E402

if TYPE_CHECKING:
    from .listen_bar import ListenBar

log = logging.getLogger(__name__)
ROLES = {"TWR": N_("Tower"), "APP": N_("Approach"), "GND": N_("Ground"), "DEL": N_("Delivery"), "ATIS": N_("ATIS (recorded weather)"),
         "INFO": N_("Information"), "RDO": N_("Airfield radio")}
MAX_ASKED = 5


def _esc(text: str) -> str:
    return GLib.markup_escape_text(text)


@dataclass(frozen=True)
class Service:
    """What the tiles do differently."""
    mode: str
    receiver_km: float
    lo: float
    hi: float
    near: Callable[[float, float], list[tuple[float, Airfield]]]
    is_voice: Callable[[float, str], bool]
    title: str
    source: Callable[[], str]
    follow_tip: str


AIR = Service("AM", airfields.RECEIVER_KM, 118e6, 137e6, airfields.airfields_near, airfields.is_voice,
              N_("Airfields near {place}"),
              lambda: _("Frequencies: OurAirports, {date}. Volunteers keep the list, so some may be out of date.").format(
                  date=airfields.data_date()),
              N_("When your frequency is quiet, hops to another airfield frequency of this band where somebody is "
                 "talking. ATIS is skipped."))
SEA = Service("FM", ports.RECEIVER_KM, 156e6, 162.05e6, ports.ports_near, ports.is_voice,
              N_("Ports near {place}"),
              lambda: _("Channels: port regulations of the maritime offices in Gdynia (2024) and Szczecin (2023). "
                        "Some ports share a channel, so a voice can come from another port or a ship."),
              N_("When your channel is quiet, hops to another port channel of this band where somebody is talking."))
RAIL = Service("FM", railways.RECEIVER_KM, 150e6, 154e6, railways.lines_near, railways.is_voice,
               N_("Railway near {place}"),
               lambda: _("Channels R1–R7 are the same in all of Poland. Which line uses which comes from hobbyist lists "
                         "and may be out of date. Lines with digital GSM-R cannot be heard."),
               N_("When your channel is quiet, hops to another train channel of this band where somebody is talking."))
SWITCH_MS = 6000           # a band switch takes a receiver about a second or two
HOLD_S = 30.0              # after a click stay there this long before following a voice elsewhere


class StationList:
    def __init__(self, bar: "ListenBar", service: Service) -> None:
        self.bar, self.ctx, self.service = bar, bar.ctx, service
        self.follower = Follower()
        self.pending: tuple[str, float] | None = None       # (receiver key, hz) to go to once connected
        self._retried = False
        self._begun = True
        self._job = 0                                       # a newer Listen click cancels an older search
        self._open: set[str] = set()
        self._labels: dict[tuple[str, float], tuple[Gtk.Label, Gtk.Button]] = {}
        self._heads: dict[str, tuple[Gtk.Label, tuple[float, ...]]] = {}
        self._rows: dict[str, Adw.ExpanderRow] = {}
        self._band = ""
        self._hop_at = 0.0
        self._hold = False
        self._chosen: tuple[Airfield, AirChannel] | None = None
        self._drawn_at = 0.0
        self._home: tuple[float, float] | None = None
        self._fields: list[tuple[float, Airfield]] = []
        self._directory = None
        self._rx: dict[str, list] = {}

    # ---------------------------------------------------------------- what is where
    def fields(self) -> list[tuple[float, Airfield]]:
        home, _place = self.bar.home()
        if home != self._home:                  # asked for with every spectrum row: search the list only once
            self._home, self._fields = home, self.service.near(*home) if home else []
        return self._fields

    def _receivers(self, field: Airfield):
        d = self.ctx.directory
        if d is not self._directory:
            self._directory, self._rx = d, {}
        if d is not None and field.ident not in self._rx:
            self._rx[field.ident] = [r for _km, r in receivers_for(field, d.receivers, self.service.receiver_km)[:MAX_ASKED]]
        return self._rx.get(field.ident, [])

    def reachable(self, field: Airfield, hz: float) -> bool | None:
        """True: a nearby receiver has a band for it; False: none has; None: not all of them were asked yet."""
        st = self.ctx.receiver_state
        rx = self._receivers(field)
        if st.status is ReceiverStatus.CONNECTED and self._near(st, field) and band_for(st.info, hz):
            return True
        unknown = False
        for r in rx:
            info = self.bar._info(r)
            if band_for(info, hz):
                return True
            unknown = unknown or (info is None and r.address not in self.bar._checked)
        return None if unknown else False

    def _near(self, st: ReceiverState, field: Airfield) -> bool:
        """The connected receiver is one of the airfield's nearby receivers."""
        return any(self._key(r.address) == st.address for r in self._receivers(field))

    @staticmethod
    def _key(address: str) -> str:
        from modules.world_sdr.router import receiver_key
        try:
            return receiver_key(address)
        except ValueError:
            return address

    @staticmethod
    def _what(c: AirChannel) -> str:
        """'Tower', or 'ch. 12 Harbour master' for a marine channel."""
        if c.role in ROLES:
            return _(ROLES[c.role])
        number = _("ch. {n}").format(n=c.role[2:]) if c.role.startswith("CH") else c.role
        return f"{number} {_(c.name)}"

    def name_at(self, st: ReceiverState) -> str:
        """'Gdańsk, ch. 14 Harbour master' for what the receiver is tuned to, or ''."""
        hz = st.frequency_khz * 1000
        rows = [(f, c) for _km, f in self.fields() if self._near(st, f) for c in f.channels if abs(c.hz - hz) <= 1000]
        if not rows:
            return ""
        field, c = self._chosen if self._chosen in rows else rows[0]
        return f"{_(field.name)}, {self._what(c)}"

    # ---------------------------------------------------------------- rows
    def fill(self, box: Gtk.ListBox) -> None:
        self._labels, self._heads, self._rows = {}, {}, {}
        rows = self.fields()
        if not rows:
            box.append(Adw.ActionRow(title=_("No airfield near this place"), subtitle=_("Set a place under “Near:”.")))
        for km, field in rows:
            box.append(self._row(km, field))
        marks = self._bookmarks()
        if marks:
            row = Adw.ExpanderRow(title=_("Saved by the receiver's owner"), title_lines=1, subtitle_lines=1,
                                  subtitle=_esc(", ".join(f"{n} {hz / 1e6:.3f}" for hz, n in marks)))
            self._keep_open(row, "bookmarks")
            for hz, name in marks:
                row.add_row(self._channel_row("bookmarks", hz, name, f"{hz / 1e6:.3f} MHz",
                                              lambda _b, f=hz: self._go(f)))
            box.append(row)
        self._paint(set())

    def _keep_open(self, row: Adw.ExpanderRow, key: str) -> None:
        row.set_expanded(key in self._open)
        row.connect("notify::expanded", lambda r, _p: (self._open.add if r.get_expanded()
                                                       else self._open.discard)(key))

    def _row(self, km: float, field: Airfield) -> Gtk.Widget:
        parts = [_("military")] if field.military else []
        if km >= 0.5 or field.channels and field.channels[0].role in ROLES:
            parts.append(_("{km} km").format(km=f"{km:,.0f}".replace(",", " ")))
        if field.note:
            parts.append(_(field.note))
        parts += [f"{c.role} {c.mhz:.3f}" if c.role in ROLES else self._what(c) for c in field.channels[:4]]
        row = Adw.ExpanderRow(title=_esc(_(field.name)), subtitle=_esc(" • ".join(parts)), title_lines=1,
                              subtitle_lines=1)
        self._keep_open(row, field.ident)
        self._rows[field.ident] = row
        state = {c: self.reachable(field, c.hz) for c in field.channels}
        now = Gtk.Label(css_classes=["lw-live-tag"], valign=Gtk.Align.CENTER, visible=False)
        row.add_suffix(now)
        voice = [c for c in field.channels if c.role not in CONTINUOUS]
        self._heads[field.ident] = (now, tuple(c.hz for c in voice))
        best = next((c for c in voice if state[c]), None) or next((c for c in voice if state[c] is None), None)
        if best is not None:
            b = Gtk.Button(label=_("Listen"), css_classes=["lw-connect-btn"], valign=Gtk.Align.CENTER,
                           tooltip_text=_("{role} {mhz:.3f} MHz: finds a nearby receiver and tunes it. A receiver has "
                                          "one tuner for all its listeners.").format(role=self._what(best), mhz=best.mhz))
            b.connect("clicked", lambda _b: self.listen(field, best))
            row.add_suffix(b)
        elif field.channels:
            row.add_suffix(Gtk.Label(label=_("no receiver nearby"), css_classes=["lw-label-dim"],
                                     valign=Gtk.Align.CENTER,
                                     tooltip_text=self._no_receiver()))
        for c in field.channels:
            note = f"{c.mhz:.3f} MHz" + (f" • {c.name}" if c.name and c.role in ROLES else "")
            row.add_row(self._channel_row(field.ident, c.hz, self._what(c), note,
                                          lambda _b, ch=c: self.listen(field, ch), state[c] is not False))
        return row

    def _channel_row(self, key: str, hz: float, title: str, note: str, action, possible: bool = True) -> Gtk.Widget:
        row = Adw.ActionRow(title=_esc(title), subtitle=_esc(note), title_lines=1, subtitle_lines=1)
        tag = Gtk.Label(css_classes=["lw-label-dim"], valign=Gtk.Align.CENTER)
        row.add_suffix(tag)
        b = Gtk.Button(label=_("Listen"), css_classes=["lw-chip"], valign=Gtk.Align.CENTER, sensitive=possible)
        if not possible:
            b.set_tooltip_text(self._no_receiver())
        b.connect("clicked", action)
        row.add_suffix(b)
        self._labels[(key, hz)] = (tag, b)
        return row

    def title(self, place: str) -> str:
        return _(self.service.title).format(place=place)

    def source_note(self) -> str:
        return self.service.source()

    def _no_receiver(self) -> str:
        return _("No public receiver within {km} km has a band with these frequencies.").format(
            km=round(self.service.receiver_km))

    # ---------------------------------------------------------------- Listen
    def _say(self, text: str) -> None:
        self.bar.panel.note(text)

    def cancel(self) -> None:
        self._job += 1
        self.pending = None

    def resume(self, hz: float) -> bool:
        """Listen again to the station picked here, if that is what played last."""
        if self._chosen is None or abs(self._chosen[1].hz - hz) > 1000:
            return False
        self.listen(*self._chosen)
        return True

    def listen(self, field: Airfield, channel: AirChannel) -> None:
        self.bar.cancel_search()                     # the newest click wins, also over the other tile
        self._chosen = (field, channel)
        self._hold, self._hop_at = field.ident != "all", 0.0     # "all channels" is there to be followed
        self.follower.reset()
        st = self.ctx.receiver_state
        self._retried = False
        if st.status is ReceiverStatus.CONNECTED and self._near(st, field) and self._band_here(channel.hz):
            self._go(channel.hz)
            return
        self._search(self._job, field, channel, list(self._receivers(field)))    # it empties its queue

    def _search(self, job: int, field: Airfield, channel: AirChannel, queue: list) -> None:
        if job != self._job:
            return
        while queue:
            r = queue.pop(0)
            info = self.bar._info(r)
            band = band_for(info, channel.hz)
            log.info("%s %.4f MHz: %s, band %s", field.name, channel.mhz, r.address, band.name if band else None)
            if band:
                self._wait_for(self._key(r.address), channel.hz)
                khz = channel.hz / 1000
                self.bar.panel.address.set_text(r.address)
                self.bar.panel.set_tuning(khz, self.service.mode, send=False)
                self.ctx.sdr_connect(r.address, khz, self.service.mode)
                self.ctx.save_settings()
                return
            if info is None and r.address not in self.bar._checked and self.ctx.runner is not None:
                from modules.world_sdr.openwebrx import probe_status

                def answered(result, rx=r) -> None:
                    ok = not isinstance(result, BaseException)
                    self.bar._checked[rx.address] = (result, "") if ok else (None, str(result)[:60])
                    self._search(job, field, channel, [rx, *queue] if ok else queue)
                self._say(_("Looking for a receiver near {airfield}: asking {name}…").format(
                    airfield=_(field.name), name=r.info.name or r.address))
                self.ctx.runner.submit(probe_status(r.address), on_done=answered, on_error=answered)
                return
        self._say(_("No public receiver near {airfield} has {mhz:.3f} MHz.").format(airfield=_(field.name),
                                                                                    mhz=channel.mhz))
        self.bar.refresh(force=True)

    def _band_here(self, hz: float) -> ReceiverBand | None:
        """The connected receiver's band for the frequency. Its answer at connect time may lack the band ranges;
        then the ranges it gave when it was asked before count, matched by name."""
        st = self.ctx.receiver_state
        band = band_for(st.info, hz)
        if band is not None or st.info is None:
            return band
        for address, (info, _error) in self.bar._checked.items():
            if info is not None and self._key(address) == st.address and (known := band_for(info, hz)) is not None:
                return next((b for b in st.info.bands if b.id and b.name == known.name), None)
        return None

    def _go(self, hz: float) -> None:
        """On the connected receiver: tune, or switch its band first."""
        st = self.ctx.receiver_state
        khz = hz / 1000
        if st.band_lo_hz <= hz <= st.band_hi_hz:
            self.bar.panel.set_tuning(khz, self.service.mode, send=True)
            return
        band = self._band_here(hz)
        log.info("%s: to %.4f MHz, band %s, %s listening", st.address, hz / 1e6, band.name if band else None, st.info.users)
        if band is None or not band.id:
            self._say(_("This receiver has no band for this"))
            return
        others = st.info.users - 1
        if others == 0:
            self._switch(st.address, band.id, khz)
            return
        d = Adw.AlertDialog(
            heading=_("Switch the receiver for everyone?"),
            body=_("{name} has one tuner. To hear {mhz:.3f} MHz it must move to “{band}”, also for the other people "
                   "listening now ({n}).").format(name=st.info.name or st.address, mhz=hz / 1e6, band=band.name,
                                                  n=others if others > 0 else "?"))
        d.add_response("cancel", _("Cancel"))
        d.add_response("switch", _("Switch"))
        d.set_default_response("cancel")
        d.set_close_response("cancel")
        d.connect("response", lambda _d, r: self._switch(st.address, band.id, khz) if r == "switch" else None)
        d.present(self.bar.get_root())

    def _switch(self, address: str, band_id: str, khz: float) -> None:
        st = self.ctx.receiver_state
        if self.ctx.runner is None or st.status is not ReceiverStatus.CONNECTED or st.address != address:
            return
        self._say(_("Switching the receiver band (for every listener)…"))
        self.ctx.runner.submit(self.ctx.receiver.select_band(band_id, khz, self.service.mode), on_error=lambda e: self._say(str(e)))
        job = self._job
        GLib.timeout_add(SWITCH_MS, lambda: self._check_switch(job, address, khz * 1000) and False)

    def _wait_for(self, address: str, hz: float) -> None:
        """Go to hz once connected. When the same receiver is connected again, its old connection is still
        reporting: nothing counts until the new one has begun."""
        st = self.ctx.receiver_state
        self.pending = (address, hz)
        self._begun = st.address != address or st.status is not ReceiverStatus.CONNECTED

    def _check_switch(self, job: int, address: str, hz: float) -> None:
        """The receiver did not move: connect to it afresh, once, which is what helps when done by hand."""
        st = self.ctx.receiver_state
        if job != self._job or st.status is not ReceiverStatus.CONNECTED or st.address != address:
            return
        if st.band_lo_hz <= hz <= st.band_hi_hz:
            return
        log.warning("%s stayed on %s after a band switch%s", address, st.band_name or st.band_id,
                    "" if self._retried else ": connecting again")
        if self._retried:
            self._say(_("The receiver did not change its band. Try again in a moment."))
            return
        self._retried = True
        self._wait_for(address, hz)
        self.ctx.sdr_connect(address, hz / 1000, self.service.mode)

    def update(self, st: ReceiverState) -> None:
        if st.status is not ReceiverStatus.CONNECTED or st.band_id != self._band:
            self._band = st.band_id
            self.follower.reset()
        if self.pending is None or st.address != self.pending[0]:
            return
        if not self._begun:
            self._begun = st.status in (ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING)
            return
        if st.status in (ReceiverStatus.ERROR, ReceiverStatus.BUSY, ReceiverStatus.DISCONNECTED):
            self.pending = None
        elif st.status is ReceiverStatus.CONNECTED and st.info is not None and any(b.id for b in st.info.bands):
            hz, self.pending = self.pending[1], None
            if abs(st.frequency_khz * 1000 - hz) > 1:
                self._go(hz)

    # ---------------------------------------------------------------- who is talking
    def _bookmarks(self) -> list[tuple[float, str]]:
        st = self.ctx.receiver_state
        if st.status is not ReceiverStatus.CONNECTED:
            return []
        return [(hz, name) for hz, name, _mode in st.bookmarks
                if self.service.lo <= hz < self.service.hi and st.band_lo_hz <= hz <= st.band_hi_hz]

    def frequencies(self) -> list[float]:
        """Voice frequencies inside the band the connected receiver is on."""
        st = self.ctx.receiver_state
        if st.status is not ReceiverStatus.CONNECTED:
            return []
        out = {c.hz for _km, f in self.fields() if self._near(st, f) for c in f.channels
               if c.role not in CONTINUOUS and self.service.is_voice(c.hz, c.name)}
        for hz, name in self._bookmarks():
            if self.service.is_voice(hz, name) and all(abs(hz - o) > 6000 for o in out):
                out.add(hz)
        return sorted(hz for hz in out if st.band_lo_hz <= hz <= st.band_hi_hz)

    def on_frame(self, frame: SpectrumFrame, now: float | None = None) -> None:
        st = self.ctx.receiver_state
        if frame.synthetic or st.status is not ReceiverStatus.CONNECTED:
            return
        now = time.monotonic() if now is None else now
        freqs = self.frequencies()
        busy = self.follower.feed(frame, freqs, now)
        if self._hold:                          # the user has just picked this one: do not run away from it
            self._hold, self._hop_at = False, now + HOLD_S
        if self.ctx.settings.air_follow and now >= self._hop_at:
            hz = self.follower.target(st.frequency_khz * 1000, freqs, now)
            if hz is not None:
                self._hop_at = now + 1.5
                self.bar.panel.set_tuning(hz / 1000, self.service.mode, send=True)
        if now - self._drawn_at >= 0.3:
            self._drawn_at = now
            self._paint(busy, now)

    def _paint(self, busy: set[float], now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        st = self.ctx.receiver_state
        live = st.status is ReceiverStatus.CONNECTED
        here = st.frequency_khz * 1000 if live else 0.0
        heard = self.follower.last_heard

        def is_busy(hz: float) -> bool:
            return any(abs(hz - b) <= 6000 for b in busy)
        near = {f.ident for _km, f in self.fields() if live and self._near(st, f)} | {"bookmarks"}
        for (key, hz), (tag, _b) in self._labels.items():
            text = ""
            if key in near:
                last = max((t for f, t in heard.items() if abs(f - hz) <= 6000), default=None)
                if is_busy(hz):
                    text = _("talking now")
                elif abs(here - hz) <= 1000:
                    text = _("you are listening")
                elif last is not None:
                    text = _("heard {n} s ago").format(n=int((now - last) // 10 * 10)) if now - last >= 10 else _("just heard")
            on = bool(text) and (is_busy(hz) or abs(here - hz) <= 1000)
            tag.set_css_classes(["lw-live-tag" if on else "lw-label-dim"])
            tag.set_label(text)
        for ident, (tag, freqs) in self._heads.items():
            talking = ident in near and any(is_busy(f) for f in freqs)
            listening = ident in near and any(abs(here - f) <= 1000 for f in freqs)
            if listening and self._chosen is not None and abs(self._chosen[1].hz - here) <= 1000:
                listening = self._chosen[0].ident == ident      # a shared channel: mark the one that was picked
            tag.set_visible(talking or listening)
            row = self._rows.get(ident)
            if row is not None:
                (row.add_css_class if listening else row.remove_css_class)("lw-playing")
            tag.set_label(_("talking now") if talking else _("you are listening"))
