"""Short-wave broadcasts: who is on the air at this hour, for which part of the world and in which language.

PROGRAMMES are the ones worth trying in and near Poland, chosen by hand from the EiBi schedule B26 (eibispace.de, free to use and copy), read on 2026-12-23: programmes for Europe
(one for the Middle East). Those on the air at 19:40 UTC that day were checked on three KiwiSDR receivers in Poland:
Turkey, Romania and China 14-59 dB above the noise; 3965 and 3975 kHz clear only near Warsaw. The other hours are from
the schedule only. Broadcasters change frequencies twice a year, so the list says nothing
outside its season: a wrong name would be worse than none.

For the rest of the world the whole schedule is used (data/broadcasts.json): what is aimed at the user's area, in a
language they are likely to understand first. That part was not checked by ear."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from core.i18n import N_

from .listen import DATA, distance_km

SEASON = (datetime(2026, 10, 25, 1, tzinfo=timezone.utc), datetime(2027, 3, 28, 1, tzinfo=timezone.utc))
SOURCE = "EiBi B26 (eibispace.de)"
NEAR_KHZ = 1.5

TRT, RRI, CRI = N_("Voice of Turkey"), N_("Radio Romania International"), N_("China Radio International")
UKR = N_("Ukrainian Radio")
GOLD, C292, WMR = "Shortwave Radio Gold", "Channel 292", "World Music Radio"
EN, DE, TR, RO, DE_EN = N_("in English"), N_("in German"), N_("in Turkish"), N_("in Romanian"), N_("in German and English")
PL, UK = N_("in Polish"), N_("in Ukrainian")
PHRASES = {EN: "E", DE: "D", TR: "TU", RO: "RO", DE_EN: "D,E", PL: "PO", UK: "UK"}
SAME = {"China Radio Int.": CRI, "Radio Romania Int.": RRI, "Voice of Turkey": TRT, "Ukrainian Radio": UKR}


@dataclass(frozen=True)
class Programme:
    khz: float
    start: int                   # hhmm UTC
    end: int                     # hhmm UTC, 2400 = midnight; smaller than start: ends on the next day
    name: str
    language: str                # a phrase ("in English"), or codes of the schedule ("E,F")
    days: str = ""               # numbers of the days, 1 = Monday, UTC; "" = every day
    target: str = ""             # area code of the schedule


# the order is the order on the screen: strong and easy to understand first
PROGRAMMES = tuple(Programme(*p) for p in (
    (13635, 1330, 1430, TRT, EN), (6050, 1930, 2030, TRT, EN), (5960, 2300, 2400, TRT, EN),
    (9620, 630, 700, RRI, EN), (15460, 1200, 1300, RRI, EN), (7375, 2130, 2200, RRI, EN), (7220, 2300, 2400, RRI, EN),
    (13790, 1200, 1400, CRI, EN), (11880, 1400, 1500, CRI, EN), (9675, 1500, 1600, CRI, EN), (7255, 1600, 1800, CRI, EN),
    (7210, 1800, 1900, CRI, EN), (7295, 1900, 2100, CRI, EN), (7285, 2100, 2200, CRI, EN), (7350, 2300, 200, CRI, EN),
    (15270, 1230, 1330, TRT, DE), (5945, 1830, 1930, TRT, DE),
    (11620, 700, 730, RRI, DE), (7320, 1500, 1600, RRI, DE),
    (5970, 1600, 1800, CRI, DE), (7305, 1800, 2000, CRI, DE),
    (9650, 400, 700, TRT, TR), (15350, 700, 1400, TRT, TR), (11815, 1400, 1700, TRT, TR), (5980, 1700, 2200, TRT, TR),
    (6145, 500, 600, RRI, RO), (9570, 1300, 1400, RRI, RO), (11950, 1400, 1600, RRI, RO), (6160, 1800, 2100, RRI, RO),
    (6070, 700, 1500, C292, DE_EN),                      # from Bavaria: heard near by day, passes over Poland at night
    (6160, 800, 1600, GOLD, DE_EN), (3975, 1600, 100, GOLD, DE_EN),
    (3965, 1600, 600, WMR, EN),
    (7305, 2000, 2100, CRI, PL),
    (1386, 1630, 1700, "Polskie Radio", PL), (1386, 2130, 330, UKR, UK),       # medium wave, from Lithuania
))
HAND_PICKED = (52.0, 19.5, 900.0)          # where the list above holds: latitude, longitude, km

# the schedule's area codes as circles: latitude, longitude, km. Countries only where stations aim at one of them.
AREAS: dict[str, tuple[float, float, float]] = {
    "Eu": (50, 15, 2400), "WEu": (48, 2, 1300), "CEu": (50, 15, 900), "EEu": (51, 30, 1400), "NEu": (61, 17, 1300),
    "SEu": (41, 12, 1500), "SEE": (43, 22, 900), "CIS": (52, 50, 3500), "Cau": (42, 44, 700), "Sib": (60, 100, 3000),
    "ME": (30, 44, 1900), "CAs": (42, 66, 1600), "SAs": (22, 79, 1900), "NIn": (28, 78, 900), "SIn": (13, 78, 900),
    "SEA": (8, 108, 2300), "FE": (34, 118, 2400), "Tib": (31, 90, 900), "NAs": (60, 100, 3000), "As": (35, 90, 5000),
    "Oc": (-25, 150, 4500), "WOc": (-10, 145, 2500), "NOc": (10, 160, 2500), "EOc": (-15, -165, 3500),
    "NAm": (44, -96, 2800), "ENA": (41, -78, 1500), "CNA": (42, -96, 1200), "WNA": (42, -117, 1400), "WNW": (45, -115, 1500),
    "Am": (15, -85, 6500), "CAm": (14, -88, 1300), "Car": (19, -73, 1500), "LAm": (-5, -70, 4800), "SAm": (-15, -60, 3300),
    "Af": (3, 20, 4500), "NAf": (30, 8, 2000), "WAf": (10, -3, 1900), "CAf": (3, 19, 1500), "EAf": (3, 38, 1700),
    "SAf": (-24, 25, 1700), "UKR": (49, 31, 650), "ROU": (46, 25, 350), "HNG": (47.2, 19.4, 220), "BLR": (53.5, 28, 320),
    "BUL": (42.7, 25.3, 270), "RUS": (56, 40, 1100), "IRN": (32.5, 54, 900), "AFG": (34, 66, 600), "PAK": (30, 70, 800),
    "CHN": (33, 112, 1500), "TWN": (23.7, 121, 250), "KRE": (39, 127, 450), "J": (36, 138, 900), "PHL": (12, 122, 800),
    "INS": (-3, 117, 2200), "MNG": (47, 104, 1000), "NPL": (28, 84, 450), "BGD": (24, 90, 300), "MYA": (20, 96, 750),
    "AUS": (-26, 134, 2100), "VUT": (-16.5, 168, 450), "SLM": (-9, 160, 500), "B": (-12, -51, 2200), "PRU": (-9.5, -75, 850),
    "CHL": (-34, -71, 1300), "CUB": (22, -79, 500), "BOL": (-17, -65, 650), "NIG": (9, 8, 600), "ETH": (9, 39.5, 600),
    "TUN": (34.5, 9.5, 400), "MOZ": (-18, 35, 900), "SDN": (15, 30, 900), "AGL": (-12, 17, 800), "SSD": (7.5, 30, 500),
    "HOL": (52.2, 5.3, 200), "USA": (39, -97, 2300),
}
BESIDE_KM = 1500.0
PER_LANGUAGE = 6


@lru_cache(maxsize=1)
def _schedule() -> tuple[tuple[Programme, ...], dict[str, list[str]]]:
    try:
        data = json.loads((DATA / "broadcasts.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return (), {}
    rows = tuple(Programme(khz, start, end, SAME.get(name, name), lang, days, target)
                 for khz, start, end, days, name, lang, target, _home in data["rows"])
    return rows, data["languages"]


def languages() -> dict[str, list[str]]:
    """code of the schedule: [English name, ISO 639-3 code]"""
    return _schedule()[1]


def _codes(iso: tuple[str, ...]) -> list[str]:
    known = {v[1]: k for k, v in languages().items()}
    return [known[x] for x in iso if x in known]


@lru_cache(maxsize=8)
def programmes(where: tuple[float, float], iso: tuple[str, ...]) -> tuple[Programme, ...]:
    """What is worth trying there, best first. ``iso``: ISO 639-3 codes of the user's languages, the best first.

    Around Poland the list chosen by hand comes first. Everything else must be aimed at the place; the smaller the area
    it is aimed at, the better."""
    by_hand = distance_km(*where, *HAND_PICKED[:2]) <= HAND_PICKED[2]
    aimed = {}
    for code, (lat, lon, km) in AREAS.items():
        away = distance_km(*where, lat, lon)
        if away <= km:
            aimed[code] = 1000.0 / (km + 500.0)
        elif away <= km + BESIDE_KM:
            aimed[code] = 0.0                       # aimed at the neighbours: often heard, but after everything else
    order = _codes(iso)
    known = {(p.name, _spoken(p)) for p in PROGRAMMES} if by_hand else set()      # their good hours are chosen above
    rows = []
    for p in _schedule()[0]:
        if p.target not in aimed or (p.name, p.language) in known:
            continue
        spoken = p.language.split(",")
        rank = min((order.index(x) for x in spoken if x in order), default=len(order))
        rows.append((not aimed[p.target], rank, -aimed[p.target], p.name, p))
    rows.sort(key=lambda x: x[:4])
    return (*(PROGRAMMES if by_hand else ()), *(x[4] for x in rows))


def in_season(now: datetime) -> bool:
    return SEASON[0] <= now < SEASON[1]


def _times(p: Programme, now: datetime) -> list[tuple[datetime, datetime]]:
    """Start and end of yesterday's, today's and tomorrow's broadcast."""
    midnight = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start, end = (timedelta(hours=t // 100, minutes=t % 100) for t in (p.start, p.end))
    if end <= start:
        end += timedelta(days=1)
    days = [midnight + timedelta(days=d) for d in (-1, 0, 1)]
    return [(d + start, d + end) for d in days if not p.days or str(d.isoweekday()) in p.days]


def on_air(now: datetime, rows: tuple[Programme, ...] = PROGRAMMES) -> list[tuple[Programme, datetime]]:
    """(programme, when it ends), as scheduled."""
    if not in_season(now):
        return []
    return [(p, end) for p in rows for start, end in _times(p, now) if start <= now < end]


def once(rows: list[tuple[Programme, datetime]], limit: int) -> list[tuple[Programme, datetime]]:
    """One row for a station in one language, one for a frequency, and not only one language."""
    out, seen, count = [], set(), {}
    for p, t in rows:
        keys = {(p.name, _spoken(p)), round(p.khz)}
        if keys & seen or count.get(_spoken(p), 0) >= PER_LANGUAGE:
            continue
        seen |= keys
        count[_spoken(p)] = count.get(_spoken(p), 0) + 1
        out.append((p, t))
    return out[:limit]


def _spoken(p: Programme) -> str:
    return PHRASES.get(p.language, p.language)


def later(now: datetime, hours: float = 12,
          rows: tuple[Programme, ...] = PROGRAMMES) -> list[tuple[Programme, datetime]]:
    """(programme, when it starts) in the next hours, the soonest first."""
    until = min(now + timedelta(hours=hours), SEASON[1])
    if not in_season(now):
        return []
    return sorted(((p, start) for p in rows for start, _end in _times(p, now) if now < start < until),
                  key=lambda x: x[1])


def at(khz: float, now: datetime, rows: tuple[Programme, ...] = PROGRAMMES) -> Programme | None:
    """The scheduled programme on this frequency now."""
    return next((p for p, _end in on_air(now, tuple(p for p in rows if abs(p.khz - khz) <= NEAR_KHZ))), None)
