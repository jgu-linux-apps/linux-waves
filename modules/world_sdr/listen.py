"""What to listen to (v0.0.6): airports, ports, railway, radio amateurs, PMR446, satellites.

A category is a set of frequency ranges with a mode. It is matched against the bands a receiver's owner set
up (OpenWebRX profiles) or the 0–30 MHz of a KiwiSDR. Nothing here claims that anyone is on the air: a
matching band only means the receiver *can* hear that service.

Quick channels are limited to internationally fixed frequencies (marine channel 16, the air emergency
frequency, the PMR446 channels, IARU calling frequencies, the ISS voice downlink). Local frequencies (towers,
port control) come from published lists (airfields.py: OurAirports, ports.py: port regulations) or the receiver
owner's own settings, never from a list made up here.

Places and airports: OurAirports (public domain), the copy used by Linux SkyTrack. Live tower audio for
airports: the LiveATC feed list copied from Linux SkyTrack; Linux Waves opens LiveATC's own page in the
browser (LiveATC is a web service with its own player and terms)."""
from __future__ import annotations

import json
import math
import unicodedata
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from core.i18n import N_
from core.models import ReceiverBand, ReceiverInfo

DATA = Path(__file__).resolve().parent / "data"
LIVEATC = "https://www.liveatc.net"


@dataclass(frozen=True)
class Channel:
    hz: float
    label: str          # msgid
    mode: str


@dataclass(frozen=True)
class Category:
    id: str
    title: str          # msgid
    icon: str
    about: str          # msgid
    ranges: tuple[tuple[float, float], ...]
    mode: str           # usual mode of the service
    channels: tuple[Channel, ...] = ()
    short: str = ""     # msgid, a few words under the tile


CATEGORIES: tuple[Category, ...] = (
    Category("air", N_("Airports"), "lw-plane-symbolic",
             N_("Air traffic control and pilots: airband 118–137 MHz, AM. Towers and approach controllers "
                "of civil and military airfields."),
             ((118e6, 136.975e6), (240e6, 400e6)), "AM",
             (Channel(121.5e6, N_("121.500 MHz – emergency (guard)"), "AM"),), short=N_("civil and military")),
    Category("sea", N_("Ports"), "lw-anchor-symbolic",
             N_("Ships, port control and coast stations: marine VHF 156–162 MHz, FM. Channel 16 is the "
                "distress and calling channel. AIS (161.975 / 162.025 MHz) is ship data, not voice."),
             ((156e6, 162.05e6),), "FM",
             (Channel(156.8e6, N_("Channel 16 – distress, safety and calling"), "FM"),
              Channel(156.65e6, N_("Channel 13 – ship to ship (bridge to bridge)"), "FM")), short=N_("ships, channel 16")),
    Category("rail", N_("Railway"), "lw-train-symbolic",
             N_("Train drivers and dispatchers: Polish railway radio around 150–154 MHz, FM (analogue, being "
                "replaced by digital GSM-R)."),
             ((150e6, 154e6),), "FM", short=N_("drivers, dispatchers")),
    Category("ham", N_("Radio amateurs"), "lw-yagi-symbolic",
             N_("Licensed radio amateurs: 2 m (144–146 MHz) and 70 cm (430–440 MHz) FM repeaters, and the "
                "short-wave bands that KiwiSDR receivers cover."),
             ((1.8e6, 29.7e6), (144e6, 146e6), (430e6, 440e6)), "FM",
             (Channel(145.5e6, N_("145.500 MHz – 2 m FM calling"), "FM"),
              Channel(433.5e6, N_("433.500 MHz – 70 cm FM calling"), "FM")), short=N_("2 m, 70 cm, short wave")),
    Category("pmr", N_("CB and PMR"), "lw-walkie-symbolic",
             N_("Drivers on CB (27 MHz, AM in Poland, channel 19) and licence-free PMR446 walkie-talkies (446.0–446.2 MHz, "
                "FM). Both have a short range: you hear what is near the receiver."),
             ((446.0e6, 446.2e6), (26.96e6, 27.41e6)), "FM",
             tuple(Channel(446.00625e6 + i * 12_500, f"PMR {i + 1}", "FM") for i in range(8))
             + (Channel(27.18e6, N_("CB channel 19 – drivers (27.180 MHz)"), "AM"),), short=N_("drivers, walkie-talkies")),
    Category("sat", N_("Satellites"), "lw-satellite-symbolic",
             N_("Weather and amateur satellites: 137–138 MHz and the 2 m / 70 cm satellite segments. Heard only "
                "while a satellite passes over the receiver, for a few minutes."),
             ((137e6, 138e6), (145.8e6, 146e6), (435e6, 438e6)), "FM",
             (Channel(145.8e6, N_("145.800 MHz – ISS voice and SSTV"), "FM"),), short=N_("passes, ISS")),
)
BY_ID = {c.id: c for c in CATEGORIES}


def overlaps(lo: float, hi: float, cat: Category) -> bool:
    return hi > lo and any(lo < r_hi and hi > r_lo for r_lo, r_hi in cat.ranges)


def covered_share(lo: float, hi: float, cat: Category) -> float:
    """Part (0..1) of the span lo..hi that lies inside the category's ranges."""
    if hi <= lo:
        return 0.0
    inside = sum(max(0.0, min(hi, r_hi) - max(lo, r_lo)) for r_lo, r_hi in cat.ranges)
    return min(1.0, inside / (hi - lo))


def fits(lo: float, hi: float, cat: Category) -> bool:
    """A band fits a category when at least half of it lies inside (a 137 MHz satellite band that touches
    the top of the airband is not an airport band). Wide ranges (a 0-30 MHz KiwiSDR) fit when they hold a
    whole range of the category."""
    if covered_share(lo, hi, cat) >= 0.5:
        return True
    return any(lo <= r_lo and r_hi <= hi for r_lo, r_hi in cat.ranges)


def matching_bands(info: ReceiverInfo | None, cat: Category) -> list[ReceiverBand]:
    """Bands of an OpenWebRX receiver (or the whole range of a KiwiSDR) that fit the category."""
    if info is None:
        return []
    if info.kind == "openwebrx":
        return [b for b in info.bands if fits(b.start_hz, b.stop_hz, cat)]
    if info.max_hz > info.min_hz and fits(info.min_hz, info.max_hz, cat):
        return [ReceiverBand("", info.name, info.min_hz, info.max_hz)]
    return []


def channels_in(lo: float, hi: float, cat: Category) -> list[Channel]:
    return [c for c in cat.channels if lo <= c.hz <= hi]


def categories_for(lo: float, hi: float) -> list[Category]:
    return [c for c in CATEGORIES if fits(lo, hi, c)]


# ---------------------------------------------------------------- places (OurAirports via SkyTrack)
@dataclass(frozen=True)
class Place:
    name: str           # city or airport name
    detail: str         # airport, country code
    lat: float
    lon: float
    icao: str = ""
    iata: str = ""


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold().replace("ł", "l"))
    return "".join(ch for ch in s if not unicodedata.combining(ch))


@lru_cache(maxsize=1)
def airports() -> tuple[Place, ...]:
    try:
        data = json.loads((DATA / "airports.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    out = []
    for iata, icao, name, city, cc, lat, lon, _rank in data.get("airports", []):
        out.append(Place(city or name, f"{name}, {cc}", float(lat), float(lon), icao or "", iata or ""))
    return tuple(out)


@lru_cache(maxsize=1)
def _cities() -> tuple[tuple[Place, tuple[str, ...]], ...]:
    """(place, all its names) for the names in cities.py; a place abroad is listed under each of its names."""
    from .cities import ABROAD, ENGLISH, POLISH, WORLD
    out = []
    for name, (lat, lon) in POLISH.items():
        out.append((Place(name, "Polska, PL", lat, lon), (name, ENGLISH[name]) if name in ENGLISH else (name,)))
    for country, lat, lon, names in WORLD:
        out.extend((Place(n, country, lat, lon), names) for n in names)
    codes = {p.iata: p for p in airports() if p.iata}
    for code, names in ABROAD.items():
        if (p := codes.get(code)) is not None:
            out.extend((replace(p, name=n), names) for n in names)
    return tuple(out)


def exact_city(text: str) -> tuple[Place, tuple[str, ...]] | None:
    """The city called exactly this ('Warszawa', 'warsaw', 'Gdansk') and the names it goes by, or None."""
    t = _norm(text.strip())
    if len(t) < 3:
        return None
    for place, names in _cities():
        if _norm(place.name) == t or (place.name, t) == (names[0], _norm(names[-1])):
            return place, names
    return next(((p, (p.name,)) for p in airports() if _norm(p.name) == t), None)


def search_places(text: str, limit: int = 8) -> list[Place]:
    """Cities and airports matching the text ('gdansk', 'Gdańsk', 'GDN', 'EPGD'); one row per city first."""
    t = _norm(text.strip())
    if len(t) < 2:
        return []
    exact, start, inside = [], [], []
    for p, names in _cities():
        if _norm(p.name) == t:
            exact.append(p)
        elif _norm(p.name).startswith(t) and len(t) >= 3:
            start.append(p)
    for p in airports():
        city = _norm(p.name)
        codes = (p.iata.casefold(), p.icao.casefold())
        if t in codes or city == t:
            exact.append(p)
        elif city.startswith(t):
            start.append(p)
        elif t in _norm(p.detail):
            inside.append(p)
    seen, out = set(), []
    for p in exact + start + inside:
        key = (p.name, p.detail.rsplit(",", 1)[-1])
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
        if len(out) >= limit:
            break
    return out


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(a)))


def nearest_airports(lat: float, lon: float, n: int = 5) -> list[tuple[float, Place]]:
    return sorted(((distance_km(lat, lon, p.lat, p.lon), p) for p in airports()), key=lambda x: x[0])[:n]


# ---------------------------------------------------------------- LiveATC towers (list from SkyTrack)
@dataclass(frozen=True)
class Tower:
    icao: str
    name: str
    url: str
    up: bool | None      # status on the day the list was checked
    checked: str


def liveatc_towers() -> list[Tower]:
    try:
        data = json.loads((DATA / "liveatc_stations.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    checked = str(data.get("checked", ""))
    out = []
    for s in data.get("stations", []):
        icao = str(s.get("icao", "")).upper()
        if len(icao) != 4:
            continue
        mount = str(s.get("mount") or "")
        url = (f"{LIVEATC}/hlisten.php?mount={mount}&icao={icao.lower()}" if mount
               else f"{LIVEATC}/search/?icao={icao}")
        status = str(s.get("status", "")).upper()
        out.append(Tower(icao, str(s.get("name", icao))[:80], url, True if status == "UP" else
                         False if status == "DOWN" else None, checked))
    return out


def towers_near(lat: float, lon: float, limit: int = 6) -> list[tuple[float, Tower]]:
    coords = {p.icao: p for p in airports() if p.icao}
    rows = []
    for t in liveatc_towers():
        p = coords.get(t.icao)
        rows.append((distance_km(lat, lon, p.lat, p.lon) if p else math.inf, t))
    rows.sort(key=lambda x: x[0])
    return rows[:limit]
