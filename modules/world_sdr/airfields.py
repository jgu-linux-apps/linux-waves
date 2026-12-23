"""Airfields and their voice frequencies (v0.0.8), civil and military, and who is talking on them now.

Frequencies: OurAirports (public domain, kept by volunteers; the date is in the data file). They can be out of
date, so the UI names the source. Nothing here says that anyone is on the air: `Follower` decides that from the
real spectrum of the connected receiver only."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

from core.models import PublicReceiver, ReceiverBand, ReceiverInfo, SpectrumFrame

from .listen import DATA, distance_km
from .scan import level_at

NEAR_KM = 300.0            # airfields listed around the user's place
RECEIVER_KM = 120.0        # a receiver further from the airfield does not hear its traffic near the ground
CONTINUOUS = ("ATIS",)     # recorded, always on the air: never a reason to hop


def is_voice(hz: float, name: str = "") -> bool:
    """False for recordings and data links (ACARS, VDL): they are on the air a lot but nobody talks there."""
    if 136.6e6 <= hz < 137e6:
        return False                       # data link channels in Europe
    text = name.casefold()
    return not any(w in text for w in ("atis", "volmet", "awos", "acars", "arinc", "sita", "vdl", "data"))


@dataclass(frozen=True)
class AirChannel:
    mhz: float             # the published channel name, e.g. 118.105
    role: str              # TWR, APP, GND, DEL, ATIS, INFO, RDO
    name: str = ""

    @property
    def hz(self) -> float:
        return channel_hz(self.mhz)


@dataclass(frozen=True)
class Airfield:
    ident: str
    name: str
    country: str
    lat: float
    lon: float
    military: bool
    channels: tuple[AirChannel, ...]
    note: str = ""         # msgid shown with the name, e.g. why it cannot be heard
    path: tuple[tuple[float, float], ...] = ()     # a railway line is not one point: heard from anywhere along it
    reach_km: float = 0.0  # receivers up to this far instead of the service's usual distance

    def distance_km(self, lat: float, lon: float) -> float:
        return min(distance_km(lat, lon, *p) for p in self.path or ((self.lat, self.lon),))


def channel_hz(mhz: float) -> float:
    """Carrier of an airband channel. 8.33 kHz channel names are not frequencies: 118.105 is 118.1000 MHz,
    118.110 is 118.1083 MHz, 118.115 is 118.1167 MHz."""
    khz = round(mhz * 1000)
    if khz >= 137_000:                     # military UHF: plain 25 kHz channels
        return khz * 1000.0
    base, sub = khz // 25 * 25, khz % 25
    if sub == 20:                          # 128.12 / 128.17: 128.125 / 128.175 with the last digit left out
        return (base + 25) * 1000.0
    return base * 1000.0 + {5: 0.0, 10: 25_000 / 3, 15: 50_000 / 3}.get(sub, sub * 1000.0)


@lru_cache(maxsize=1)
def _load() -> tuple[str, tuple[Airfield, ...]]:
    try:
        data = json.loads((DATA / "airfields.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "", ()
    order = {r: i for i, r in enumerate(("TWR", "APP", "INFO", "RDO", "GND", "DEL", "ATIS"))}
    return str(data.get("date", "")), tuple(
        Airfield(i, n, cc, lat, lon, bool(mil),
                 tuple(sorted((AirChannel(*c) for c in ch), key=lambda c: (order.get(c.role, 9), c.mhz))))
        for i, n, cc, lat, lon, mil, ch in data.get("airfields", []))


def data_date() -> str:
    return _load()[0]


def airfields_near(lat: float, lon: float, limit: int = 12, max_km: float = NEAR_KM) -> list[tuple[float, Airfield]]:
    rows = ((distance_km(lat, lon, a.lat, a.lon), a) for a in _load()[1])
    return sorted((x for x in rows if x[0] <= max_km), key=lambda x: x[0])[:limit]


def band_for(info: ReceiverInfo | None, hz: float) -> ReceiverBand | None:
    """The receiver's band that holds the frequency, the one with it furthest from the band's edges."""
    if info is None:
        return None
    fit = [b for b in info.bands if b.start_hz + 10e3 <= hz <= b.stop_hz - 10e3]
    return max(fit, key=lambda b: min(hz - b.start_hz, b.stop_hz - hz), default=None)


def receivers_for(field: Airfield, receivers, max_km: float = RECEIVER_KM) -> list[tuple[float, PublicReceiver]]:
    """OpenWebRX receivers close enough to the airfield, nearest first (their bands may be unknown)."""
    max_km = field.reach_km or max_km
    rows = [(field.distance_km(r.info.lat, r.info.lon), r) for r in receivers
            if r.info.kind == "openwebrx" and r.info.lat is not None and r.info.lon is not None]
    return sorted((x for x in rows if x[0] <= max_km), key=lambda x: x[0])


class Follower:
    """Which of the given frequencies has a signal now, and when to move to it.

    A signal must last (HOLD_ON rows) before it counts. The current frequency is kept while it is busy and
    QUIET_S after it; a carrier longer than STUCK_S is a spur or a recording, not a conversation."""
    THRESHOLD_DB = 7.0         # a quiet airband channel stays within about 3 dB of the floor (real receivers)
    HOLD_ON = 2
    QUIET_S = 4.0
    STUCK_S = 90.0

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._rows: dict[float, int] = {}
        self._since: dict[float, float] = {}
        self.last_heard: dict[float, float] = {}

    def busy(self, now: float) -> set[float]:
        return {hz for hz, n in self._rows.items()
                if n >= self.HOLD_ON and now - self._since.get(hz, now) < self.STUCK_S}

    def feed(self, frame: SpectrumFrame, freqs, now: float) -> set[float]:
        """One real spectrum row; returns the frequencies somebody is talking on."""
        if frame.synthetic:
            return set()
        for hz in freqs:
            if level_at(frame, hz, 8000.0) >= self.THRESHOLD_DB:
                if not self._rows.get(hz):
                    self._since[hz] = now
                self._rows[hz] = self._rows.get(hz, 0) + 1
            else:
                self._rows[hz] = 0
        busy = self.busy(now)
        for hz in busy:
            self.last_heard[hz] = now
        return busy

    def target(self, current_hz: float, freqs, now: float) -> float | None:
        """Frequency to hop to, or None to stay."""
        busy = self.busy(now)
        here = min(freqs, key=lambda f: abs(f - current_hz), default=None)
        if here is None or abs(here - current_hz) > 3000:
            return None                    # the user tuned somewhere else: leave them there
        if here in busy or now - self.last_heard.get(here, -1e9) < self.QUIET_S:
            return None
        others = [f for f in freqs if f in busy and f != here]
        return min(others, key=lambda f: self._since.get(f, now), default=None)
