"""Airports, Ports and Railway tiles (v0.0.8): airfields or ports near the user, their frequencies and one Listen button.

Listen finds a nearby OpenWebRX receiver that has the frequency (asking each candidate once for its bands),
connects, moves its tuner to the right band and tunes. The tuner is shared: when other people are listening the
user is asked first. "Talking now" and hopping between frequencies come from the receiver's real spectrum."""
from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import ReceiverBand, ReceiverState, ReceiverStatus, SpectrumFrame  # noqa: E402
from modules.world_sdr import airfields, ports, railways, world  # noqa: E402
from modules.world_sdr.airfields import CONTINUOUS, AirChannel, Airfield, Follower, band_for, receivers_for  # noqa: E402
from modules.world_sdr.checked import HEARS, WHERE  # noqa: E402
from modules.world_sdr.listen import distance_km  # noqa: E402
from modules.world_sdr.seats import FREE, FULL, NONE, SILENT  # noqa: E402

if TYPE_CHECKING:
    from .listen_bar import ListenBar

log = logging.getLogger(__name__)
ROLES = {"TWR": N_("Tower"), "APP": N_("Approach"), "GND": N_("Ground"), "DEL": N_("Delivery"), "ATIS": N_("ATIS (recorded weather)"),
         "INFO": N_("Information"), "RDO": N_("Airfield radio")}
MAX_ASKED = 5
FAR_ASKED = 5            # receivers known for a service that are asked for a free place, the nearest first
LONG = 30                # a place with more channels gets their rows only when it is opened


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
    hint: str                  # its name in checked.HEARS
    own_km: float              # how far the user's own antenna is expected to hear it
    also: tuple[tuple[float, float], ...] = ()     # the same service elsewhere in the world

    @property
    def ranges(self) -> tuple[tuple[float, float], ...]:
        return ((self.lo, self.hi), *self.also)


AIR = Service("AM", airfields.RECEIVER_KM, 118e6, 137e6, airfields.airfields_near, airfields.is_voice,
              N_("Airfields near {place}"),
              lambda: _("Frequencies: OurAirports, {date}. Volunteers keep the list, so some may be out of date.").format(
                  date=airfields.data_date()),
              N_("When your frequency is quiet, hops to another airfield frequency of this band where somebody is "
                 "talking. ATIS is skipped."), "air", 80.0)
SEA = Service("FM", ports.RECEIVER_KM, 156e6, 162.05e6, ports.ports_near, ports.is_voice,
              N_("Ports near {place}"),
              lambda: _("Channels: port regulations of the maritime offices in Gdynia (2024) and Szczecin (2023). "
                        "Some ports share a channel, so a voice can come from another port or a ship. Elsewhere: the marine "
                        "channels that are the same all over the world."),
              N_("When your channel is quiet, hops to another port channel of this band where somebody is talking."), "sea", 50.0)
RAIL = Service("FM", railways.RECEIVER_KM, 150e6, 154e6, railways.lines_near, railways.is_voice,
               N_("Railway near {place}"),
               lambda: _("Channels R1–R7 are the same in all of Poland. Which line uses which comes from a hobbyist list "
                         "of 2011 and may be out of date. Lines with digital GSM-R cannot be heard. In the USA and Canada all "
                         "railways share the channels 160.215–161.565 MHz."),
               N_("When your channel is quiet, hops to another train channel of this band where somebody is talking."), "rail", 40.0,
               ((160.2e6, 161.6e6),))
SWITCH_MS = 6000           # a band switch takes a receiver about a second or two
MAX_PLACES = 5          # places the large Listen button tries before it gives up
FAILED_S = 300.0        # a receiver that was full or silent is asked last for this long
FAR_KM = 30.0           # from here on a card says where the receiver stands
SEAT_S = 600.0          # what a receiver said about its free places is believed for this long
HOLD_S = 30.0              # after a click stay there this long before following a voice elsewhere


@dataclass(frozen=True)
class Offer:
    """What a card can promise now."""
    state: str = ""                         # around the user: FREE, FULL, SILENT, NONE or "" (not known yet)
    receiver: object = None                 # the nearest receiver this is about
    waiting_for: tuple = ()                 # full ones near the user: one of them may get a free place
    far: object = None                      # a free one elsewhere, when there is none around the user
    far_km: float = 0.0
    others: tuple = ()                      # all the free ones elsewhere, the nearest first


class StationList:
    def __init__(self, bar: "ListenBar", service: Service) -> None:
        self.bar, self.ctx, self.service = bar, bar.ctx, service
        self.follower = Follower()
        self.pending: tuple[str, float] | None = None       # (receiver key, hz) to go to once connected
        self._switching: tuple[str, float] | None = None    # (receiver key, hz) of the last band switch
        self._retried = False
        self._begun = True
        self._job = 0                                       # a newer Listen click cancels an older search
        self._open: set[str] = set()
        self._labels: dict[tuple[str, float], tuple[Gtk.Label, Gtk.Button]] = {}
        self._heads: dict[str, tuple[Gtk.Label]] = {}
        self._rows: dict[str, Adw.ExpanderRow] = {}
        self._band = ""
        self._hop_at = 0.0
        self._hold = False
        self._rest: tuple | None = None                     # the search to go on with if this receiver is full
        self._tried: set[str] | None = None                 # places the large Listen button has tried
        self._chosen: tuple[Airfield, AirChannel] | None = None
        self._drawn_at = 0.0
        self._home: tuple[float, float] | None = None
        self._fields: list[tuple[float, Airfield]] = []
        self._visit: list[tuple[float, Airfield]] = []      # places around a far receiver the user chose to hear
        self._directory = None
        self._rx: dict[tuple, list] = {}
        self._busy: set[float] = set()                      # frequencies somebody is talking on right now

    # ---------------------------------------------------------------- what is where
    def fields(self) -> list[tuple[float, Airfield]]:
        home, _place = self.bar.home()
        if home != self._home:                  # asked for with every spectrum row: search the list only once
            self._home, self._fields, self._visit = home, self.service.near(*home) if home else [], []
        return self._fields

    def _heard_fields(self) -> list[tuple[float, Airfield]]:
        """The places near the user, and those around the far receiver they listen to."""
        return self.fields() + self._visit

    def own(self, field: Airfield | None = None):
        """The user's own antenna, when it can hear the place (None: any of the places near the user)."""
        home, _place = self.bar.home()
        r = self.ctx.antenna(home)
        if r is None:
            return None
        fields = [f for _km, f in self.fields() if f.channels and not f.note] if field is None else [field]
        return r if any(f.distance_km(r.info.lat, r.info.lon) <= self.service.own_km for f in fields) else None

    def _receivers(self, field: Airfield) -> list:
        """The user's own antenna first, then receivers on the internet."""
        own = self.own(field)
        return [*([own] if own is not None else ()), *self._online(field)]

    def _online(self, field: Airfield) -> list:
        d = self.ctx.directory
        if d is not self._directory:
            self._directory, self._rx = d, {}
        key = (field.ident, field.lat, field.lon)          # "all train channels" exists in every city
        if d is not None and key not in self._rx:
            near = receivers_for(field, d.receivers, self.service.receiver_km)
            near.sort(key=lambda x: not self._hinted(x[1]))        # stable: by distance within both halves
            self._rx[key] = [r for _km, r in near[:MAX_ASKED]]
        return self._rx.get(key, [])

    def _hinted(self, r) -> bool:
        return self.service.hint in HEARS.get(r.address, ()) or world.hears(r.address, self.service.hint)

    def hinted(self, limit: int = FAR_ASKED) -> list:
        """The nearest receivers that are known for this service, wherever they are."""
        d, (home, _place) = self.ctx.directory, self.bar.home()
        if d is None or home is None:
            return []
        rows = [(distance_km(*home, r.info.lat, r.info.lon), i, r) for i, r in enumerate(d.receivers)
                if r.info.lat is not None and r.info.lon is not None and self._hinted(r)]
        return [r for _km, _i, r in sorted(rows, key=lambda x: x[:2])[:limit]]

    def _in_turn(self, field: Airfield) -> list:
        """The receivers to try for a click: those that were full or silent a moment ago go last."""
        now = time.monotonic()
        return sorted(self._receivers(field),
                      key=lambda r: now - self.bar.failed_at.get(self._key(r.address), -math.inf) < FAILED_S)

    # ---------------------------------------------------------------- free places
    def seat(self, r) -> str:
        """FREE, FULL or SILENT as the receiver answered lately; "" when it was not asked."""
        key, st = self._key(r.address), self.ctx.receiver_state
        if st.status is ReceiverStatus.CONNECTED and st.address == key:
            return FREE                                     # the user's own place
        state, at = self.bar.seats.get(key, ("", -math.inf))
        # nobody can take the user's own antenna; it only may have failed a moment ago
        return state if time.monotonic() - at < SEAT_S else FREE if r.info.kind == "usb" else ""

    def _may_hear(self, field: Airfield) -> list:
        """Receivers of the place that have a band for it, or were not asked about their bands yet."""
        voice = self._voice(field)
        out = []
        for r in self._receivers(field):
            info = self.bar._info(r)
            if voice and (info is None and self.seat(r) != NONE or any(band_for(info, c.hz) for c in voice)):
                out.append(r)
        return out

    def _best_state(self, receivers: list) -> str:
        states = [self.seat(r) for r in receivers]
        if not states:
            return NONE
        # one that said "full" tells more than another one that nobody asked
        return next((s for s in (FREE, FULL, "", SILENT) if s in states), NONE)

    def place_state(self, field: Airfield) -> str:
        return self._best_state(self._may_hear(field))

    def offer(self) -> Offer:
        d, (home, _place) = self.ctx.directory, self.bar.home()
        if home is None or d is None and self.own() is None:
            return Offer()
        near: dict[str, object] = {}
        for _km, f in self.fields():
            if not f.note:
                near.update((r.address, r) for r in self._may_hear(f))
        rows = list(near.values())
        state = self._best_state(rows)
        about = next((r for r in rows if self.seat(r) == state), None)
        full = tuple(r for r in rows if self.seat(r) == FULL)
        if state in ("", FREE):
            return Offer(state, about)
        far = sorted(((distance_km(*home, r.info.lat, r.info.lon), r) for r in (d.receivers if d is not None else ())
                      if self._hinted(r) and r.address not in near and self.seat(r) == FREE
                      and self._far_place(r) is not None), key=lambda x: x[0])
        return Offer(state, about, full, *((far[0][1], far[0][0]) if far else (None, 0.0)), tuple(r for _km, r in far))

    def _far_place(self, r) -> tuple[Airfield, AirChannel] | None:
        """What to play on a receiver somewhere else: the first place around it that it has a band for."""
        info = self.bar._info(r)
        for _km, f in self.service.near(r.info.lat, r.info.lon):
            if not f.note and receivers_for(f, [r], self.service.receiver_km):
                for c in self._voice(f):
                    if band_for(info, c.hz):
                        return f, c
        return None

    def play_far(self, r) -> None:
        """Only from a button that names the place: never instead of what is near the user."""
        found = self._far_place(r)
        if found is None:
            self._none_found()
            return
        self.fields()
        self._visit = self.service.near(r.info.lat, r.info.lon)
        self.listen(*found, hold=False, queue=[r])

    @staticmethod
    def where(r, start: bool = False) -> str:
        """'in Krosno', or with ``start`` 'from Krosno'. '' or '(Toruń)' for receivers without prepared words."""
        if r.info.kind == "usb":
            return r.info.name
        if r.address in WHERE:
            return _(WHERE[r.address][start])
        town = railways.town_near(r.info.lat, r.info.lon) if r.info.lat is not None and r.info.lon is not None else ""
        town = town or world.place_of(r.address)
        return f"({town})" if town and not start else ""

    @classmethod
    def listen_label(cls, r) -> str:
        """'Listen from Krosno' or 'Listen: Hamburg, DE'; the place is on the button, so nobody takes it for theirs."""
        if start := cls.where(r, start=True):
            return _("Listen {from_where}").format(from_where=start)
        place = cls.where(r).strip("()")
        return _("Listen: {place}").format(place=place) if place else _("Listen")

    def heard_from(self, field: Airfield) -> tuple[float, str] | None:
        """(km from the user, town) of the receiver a click would use, when it stands far enough to matter: a
        train heard there is not a train here. None: near, or not known yet."""
        home, _place = self.bar.home()
        if self.service.hint != "rail" or home is None or not field.channels:
            return None
        hz = self._voice(field)[0].hz
        r = next((r for r in self._in_turn(field) if self._hinted(r) or band_for(self.bar._info(r), hz)), None)
        if r is None or r.address in self.bar._checked and not band_for(self.bar._info(r), hz):
            return None
        km = distance_km(*home, r.info.lat, r.info.lon)
        town = railways.town_near(r.info.lat, r.info.lon)
        return (km, town) if km >= FAR_KM and town else None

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
        rows = [(f, c) for _km, f in self._heard_fields() if self._near(st, f) for c in f.channels
                if abs(c.hz - hz) <= 1000]
        if not rows:
            return ""
        field, c = self._chosen if self._chosen in rows else rows[0]
        name = _(field.name)
        if field.ident == "all" and st.info is not None and st.info.lat is not None and st.info.lon is not None and (
                town := railways.town_near(st.info.lat, st.info.lon)):
            name = _("Trains around {town}").format(town=town)
        return f"{name}, {self._what(c)}"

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
        self._heads[field.ident] = (now,)
        best = self.best(field)
        if best is not None:                     # a line that may be digital does not invite with a blue button
            b = Gtk.Button(label=_("Listen"), css_classes=["lw-chip" if field.note else "lw-connect-btn"],
                           valign=Gtk.Align.CENTER,
                           tooltip_text=_("{role} {mhz:.3f} MHz: finds a nearby receiver and tunes it. A receiver has "
                                          "one tuner for all its listeners.").format(role=self._what(best), mhz=best.mhz))
            b.connect("clicked", lambda _b: self.listen(field, best))
            row.add_suffix(b)
        elif field.channels:
            row.add_suffix(Gtk.Label(label=_("no receiver nearby"), css_classes=["lw-label-dim"],
                                     valign=Gtk.Align.CENTER,
                                     tooltip_text=self.no_receiver(field)))
        def fill(*_a: object) -> None:
            if getattr(row, "filled", False):
                return
            row.filled = True
            for c in field.channels:
                note = f"{c.mhz:.3f} MHz" + (f" • {c.name}" if c.name and c.role in ROLES else "")
                row.add_row(self._channel_row(field.ident, c.hz, self._what(c), note,
                                              lambda _b, ch=c: self.listen(field, ch), state[c] is not False))
        if len(field.channels) <= LONG or row.get_expanded():
            fill()
        else:
            row.connect("notify::expanded", fill)
        return row

    def _channel_row(self, key: str, hz: float, title: str, note: str, action, possible: bool = True) -> Gtk.Widget:
        row = Adw.ActionRow(title=_esc(title), subtitle=_esc(note), title_lines=1, subtitle_lines=1)
        tag = Gtk.Label(css_classes=["lw-label-dim"], valign=Gtk.Align.CENTER)
        row.add_suffix(tag)
        b = Gtk.Button(label=_("Listen"), css_classes=["lw-chip"], valign=Gtk.Align.CENTER, sensitive=possible)
        if not possible:
            b.set_tooltip_text(self.no_receiver())
        b.connect("clicked", action)
        row.add_suffix(b)
        self._labels[(key, hz)] = (tag, b)
        return row

    def title(self, place: str) -> str:
        return _(self.service.title).format(place=place)

    def source_note(self) -> str:
        return self.service.source()

    def no_receiver(self, field: Airfield | None = None) -> str:
        reach = field.reach_km if field else max((f.reach_km for _km, f in self.fields()), default=0.0)
        return _("No public receiver within {km} km has a band with these frequencies.").format(
            km=round(reach or self.service.receiver_km))

    # ---------------------------------------------------------------- Listen
    @staticmethod
    def _voice(field: Airfield) -> list[AirChannel]:
        return [c for c in field.channels if c.role not in CONTINUOUS]

    def best(self, field: Airfield) -> AirChannel | None:
        """The channel to start with: one a receiver has for sure, else one that was not asked about yet."""
        voice = self._voice(field)
        state = {c: self.reachable(field, c.hz) for c in voice}
        return next((c for c in voice if state[c]), None) or next((c for c in voice if state[c] is None), None)

    def play(self, field: Airfield | None = None) -> None:
        """One place, or (None) the nearest that can be heard, from there at once to wherever somebody talks."""
        if field is not None:
            channel = self.best(field)
            if channel is not None:
                self.listen(field, channel)
            else:
                self._none_found()
        elif not self._play_next(set()):
            self._none_found()

    def _play_next(self, tried: set[str], free_only: bool = False) -> bool:
        choice = [(f, c) for _km, f in self.fields()
                  if not f.note and f.ident not in tried and (c := self.best(f)) is not None]
        if not choice or len(tried) >= MAX_PLACES:
            return False
        sure = [(f, c) for f, c in choice if self.reachable(f, c.hz)]
        free = [(f, c) for f, c in sure if self.place_state(f) == FREE]
        own = [(f, c) for f, c in free if (r := self.own(f)) is not None and self.seat(r) == FREE]
        if free_only and not free:
            return False
        field, channel = (own or free or sure or choice)[0]
        self.listen(field, channel, hold=False, tried=tried | {field.ident})
        return True

    def _none_found(self) -> None:
        self.bar.show_searching(False)
        self._say(self.no_receiver())

    def _say(self, text: str) -> None:
        self.bar.panel.note(text)

    def cancel(self) -> None:
        self._job += 1
        self.pending = self._tried = self._rest = None

    def resume(self, hz: float) -> bool:
        """Listen again to the station picked here, if that is what played last."""
        if self._chosen is None or abs(self._chosen[1].hz - hz) > 1000:
            return False
        self.listen(*self._chosen, hold=self._hold)
        return True

    def listen(self, field: Airfield, channel: AirChannel, hold: bool = True, tried: set[str] | None = None,
               queue: list | None = None) -> None:
        self.bar.cancel_search()                     # the newest click wins, also over the other tile
        self._tried = tried                          # set: when nobody has this one, go on to the next place
        self._chosen = (field, channel)
        everything = field.ident == "all" or field.ident.startswith(world.HERE)
        self._hold, self._hop_at = hold and not everything, 0.0           # "all channels" is there to be followed
        self.follower.reset()
        st = self.ctx.receiver_state
        self._retried = False
        queue = self._in_turn(field) if queue is None else queue
        own_first = bool(queue) and queue[0].info.kind == "usb" and st.address != queue[0].address
        if st.status is ReceiverStatus.CONNECTED and not own_first and self._near(st, field) and self._band_here(channel.hz):
            self._go(channel.hz)
            return
        self._search(self._job, field, channel, queue)

    def _search(self, job: int, field: Airfield, channel: AirChannel, queue: list, failed: bool = False) -> None:
        """Ask the receivers in the queue until one has the band. ``failed``: one that has it was full or silent."""
        if job != self._job:
            return
        while queue:
            r = queue.pop(0)
            info = self.bar._info(r)
            band = band_for(info, channel.hz)
            log.info("%s %.4f MHz: %s, band %s", field.name, channel.mhz, r.address, band.name if band else None)
            if band:
                self._wait_for(self._key(r.address), channel.hz)
                self._rest = (job, field, channel, queue)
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
                    self._search(job, field, channel, [rx, *queue] if ok else queue, failed)
                self.bar.show_searching(True)
                self._say(_("Looking for a receiver near {airfield}: asking {name}…").format(
                    airfield=_(field.name), name=r.info.name or r.address))
                self.ctx.runner.submit(probe_status(r.address), on_done=answered, on_error=answered)
                return
        if failed:
            # the large button promised something to hear: go on, but only to a place that said it is free
            if self._tried is None or not self._play_next(self._tried, free_only=True):
                self.bar.show_failed(self.ctx.receiver_state)
            return
        if self._tried is not None and self._play_next(self._tried):
            return
        if field.ident == "all":
            self._none_found()
            self.bar.refresh(force=True)
            return
        self.bar.show_searching(False)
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
        if st.band_lo_hz <= hz <= st.band_hi_hz or st.info is not None and st.info.kind == "usb":
            self.bar.panel.set_tuning(khz, self.service.mode, send=True)     # the user's own tuner moves without asking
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
        self._switching = (address, khz * 1000)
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
        if st.status in (ReceiverStatus.ERROR, ReceiverStatus.BUSY):
            self.bar.failed_at[st.address] = time.monotonic()
            self.bar.seats[st.address] = (FULL if st.status is ReceiverStatus.BUSY else SILENT, time.monotonic())
        elif st.status is ReceiverStatus.CONNECTED:
            self.bar.failed_at.pop(st.address, None)
            self.bar.seats[st.address] = (FREE, time.monotonic())       # the user's own place; free again after Stop
        if st.status is not ReceiverStatus.CONNECTED or st.band_id != self._band:
            self._band = st.band_id
            self.follower.reset()
            self._busy = set()
        if st.band_refused and self._switching is not None and st.address == self._switching[0]:
            self._refused(st)
            return
        if self.pending is None or st.address != self.pending[0]:
            return
        if not self._begun:
            self._begun = st.status in (ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING)
            return
        if st.status in (ReceiverStatus.ERROR, ReceiverStatus.BUSY, ReceiverStatus.DISCONNECTED):
            self.pending, rest = None, self._rest
            own = st.info is not None and st.info.kind == "usb"      # say what is wrong with it, do not play something else
            if st.status is not ReceiverStatus.DISCONNECTED and rest is not None and rest[3] and not own:
                log.info("%s: %s, trying the next receiver", st.address, st.status.value)
                GLib.idle_add(lambda: self._search(*rest, failed=True) and False)     # after everybody saw this state
        elif st.status is ReceiverStatus.CONNECTED and st.info is not None and any(b.id for b in st.info.bands):
            hz, self.pending = self.pending[1], None
            if abs(st.frequency_khz * 1000 - hz) > 1:
                self._go(hz)

    def _refused(self, st: ReceiverState) -> None:
        """The tuner is locked. Forget the band for this session and go on to the next receiver."""
        (_address, hz), self._switching = self._switching, None
        log.info("%s: the tuner is locked, trying the next receiver", st.address)
        for r in self.ctx.directory.receivers if self.ctx.directory else ():
            if self._key(r.address) == st.address and (info := self.bar._info(r)) is not None:
                self.bar._checked[r.address] = (replace(info, bands=tuple(
                    b for b in info.bands if not b.start_hz <= hz <= b.stop_hz)), "")
        rest = self._rest
        self._job += 1                          # the check for a switch that did not happen is not needed any more

        def go_on() -> bool:
            if rest is None or not rest[3]:
                self.ctx.sdr_disconnect()       # it would only play something nobody asked for
                self.bar.show_failed(st)
                self.bar.on_searched()
            else:
                self._search(self._job, *rest[1:], failed=True)
            return False
        GLib.idle_add(go_on)                    # after everybody saw this state

    # ---------------------------------------------------------------- who is talking
    def _bookmarks(self) -> list[tuple[float, str]]:
        st = self.ctx.receiver_state
        if st.status is not ReceiverStatus.CONNECTED:
            return []
        return [(hz, name) for hz, name, _mode in st.bookmarks
                if any(lo <= hz < hi for lo, hi in self.service.ranges) and st.band_lo_hz <= hz <= st.band_hi_hz]

    def frequencies(self) -> list[float]:
        """Voice frequencies inside the band the connected receiver is on."""
        st = self.ctx.receiver_state
        if st.status is not ReceiverStatus.CONNECTED:
            return []
        out = {c.hz for _km, f in self._heard_fields() if self._near(st, f) for c in f.channels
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
            self.bar.show_hearing(self.hearing(now))

    def _paint(self, busy: set[float], now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        st = self.ctx.receiver_state
        live = st.status is ReceiverStatus.CONNECTED
        here = st.frequency_khz * 1000 if live else 0.0
        heard = self.follower.last_heard

        self._busy = busy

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
        states, playing = self.states(), self._listening()
        for ident, (tag,) in self._heads.items():
            state = states.get(ident, "")
            tag.set_visible(bool(state))
            row = self._rows.get(ident)
            if row is not None:
                (row.add_css_class if ident == playing else row.remove_css_class)("lw-playing")
            tag.set_label(_("talking now") if state == "talking" else _("you are listening"))

    def _listening(self) -> str:
        """Ident of the place the receiver is tuned to, or ''. A shared channel counts as the one that was picked."""
        st = self.ctx.receiver_state
        if st.status is not ReceiverStatus.CONNECTED:
            return ""
        here = st.frequency_khz * 1000
        found = [f for _km, f in self._heard_fields() if self._near(st, f)
                 and any(abs(here - c.hz) <= 1000 for c in self._voice(f))]
        if self._chosen in [(f, c) for f in found for c in f.channels if abs(c.hz - here) <= 1000]:
            return self._chosen[0].ident
        return found[0].ident if found else ""

    def states(self) -> dict[str, str]:
        """ident -> 'talking' or 'listening', for the places where something is going on."""
        st = self.ctx.receiver_state
        if st.status is not ReceiverStatus.CONNECTED:
            return {}
        out = {f.ident: "talking" for _km, f in self._heard_fields()
               if any(abs(c.hz - b) <= 6000 for c in self._voice(f) for b in self._busy) and self._near(st, f)}
        if (ident := self._listening()):
            out.setdefault(ident, "listening")
        return out

    def quiet(self) -> None:
        """No spectrum any more (switched off, disconnected): nobody knows who talks."""
        self._busy = set()
        self.bar.show_hearing(("", ""))

    def hearing(self, now: float) -> tuple[str, str]:
        """(kind, text) for the player bar; ('', '') when this is not one of the known channels. It says why it is
        silent: most first-time listeners take the silence between calls for a fault."""
        st = self.ctx.receiver_state
        here = st.frequency_khz * 1000
        freqs = self.frequencies()
        if all(abs(hz - here) > 1000 for hz in freqs):
            return "", ""
        if any(abs(hz - here) <= 6000 for hz in self._busy):
            return "talking", _("Somebody is talking now")
        if self._chosen is not None and self._chosen[0].note and self._chosen[0].ident == self._listening():
            return "warn", _("Quiet. This line may be digital by now, and digital radio cannot be heard.")
        follow = self.ctx.settings.air_follow
        last = max((t for hz, t in self.follower.last_heard.items() if follow or abs(hz - here) <= 6000), default=None)
        if last is None:
            return "quiet", _("Quiet on the channel. That is normal: calls are short.")
        s = int(now - last)
        ago = _("{n} s ago").format(n=max(10, s // 10 * 10)) if s < 60 else _("{n} min ago").format(n=s // 60)
        return "quiet", _("Quiet on the channel. Last voice: {ago}.").format(ago=ago)
