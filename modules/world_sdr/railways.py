"""Polish railway radio near the user (v0.0.8): analogue train channels R1-R7, 150 MHz, FM. Listening only.

Sources (checked 2026-12-21):
 - Channel frequencies: the same R1-R8 values in transportszynowy.pl, radioreference.com (db/aid/9877),
   radioszynka.pl and czestotliwosci.pl.tl. The SKM r-5 instruction (14 Nov 2024) confirms the numbering: train
   channels 1-7, rescue channel 8, test channel 10.
 - Channel per line: "Polskie Koleje Państwowe, kanały podstawowe" (aljandor.ovh, a hobbyist's PDF of 2011); around
   Gdańsk it agrees with czestotliwosci.pl.tl. Old, so a line can have moved to another channel since.
 - Where the lines run (data/railways.json, made by tools/build_railways.py): station positions from Wikidata, CC0.
 - GSM-R (digital, cannot be heard with a receiver like this): since 14 Dec 2025 around Warsaw and Gdańsk, since
   8 March 2026 on lines 1 Żyrardów - Koluszki, 2, 3, 9, 11, 12, 17, 132, 275, 282 (PKP PLK, 20 Feb 2026, via
   rynek-kolejowy.pl); tests on line 4 were planned for August 2026; on the PKM lines 248 and 253 per instruction
   PKM-04 (9 April 2025). Elsewhere 150 MHz stays until the end of 2029 (UTK, 12 Feb 2026)."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from core.i18n import N_

from . import world
from .airfields import AirChannel, Airfield, airfields_near
from .listen import distance_km

NEAR_KM = 120.0
RECEIVER_KM = 50.0         # from some point of the line
ANY_TRAIN_KM = 150.0       # "all train channels": not one line, but the trains around whichever receiver is free
MAX_LINES, MAX_DIGITAL = 12, 3
TOWN_KM = 25.0
BORDER_KM = 10.0
CHANNELS = {1: 150.100, 2: 150.150, 3: 150.225, 4: 150.325, 5: 150.375, 6: 150.450, 7: 150.575, 8: 150.500}
TRAIN = N_("train radio")
RESCUE = N_("rescue")
DIGITAL = N_("digital GSM-R, cannot be heard")
MAYBE = N_("may be digital by now")
DATA = Path(__file__).parent / "data" / "railways.json"


def _ch(n: int) -> AirChannel:
    return AirChannel(CHANNELS[n], f"R{n}", RESCUE if n == 8 else TRAIN)


def _line(ident: str, name: str, lat: float, lon: float, *channels: int, note: str = "") -> Airfield:
    return Airfield(ident, name, "PL", lat, lon, False, tuple(_ch(n) for n in channels), note)


LINES: tuple[Airfield, ...] = (
    _line("wejherowo", "Gdynia – Rumia – Reda – Wejherowo", 54.570, 18.390, 6),
    _line("skm", "SKM Gdańsk – Gdynia", 54.440, 18.560, 6, note=MAYBE),
    _line("hel", "Reda – Puck – Hel", 54.720, 18.410, 1),
    _line("koscierzyna", "Gdynia – Osowa – Kościerzyna", 54.430, 18.440, 4),
    _line("lebork", "Wejherowo – Lębork – Słupsk", 54.590, 18.000, 3),
    _line("kartuzy", "Pruszcz Gdański – Kartuzy", 54.300, 18.400, 2),
    _line("elblag", "Malbork – Elbląg", 54.090, 19.200, 2),
    _line("main", "Tczew – Gdańsk – Gdynia", 54.350, 18.640, note=DIGITAL),
    _line("pkm", "PKM Gdańsk Wrzeszcz – Osowa", 54.380, 18.530, note=DIGITAL),
)


def _along(points: list[tuple[float, float]], step_km: float = 10.0) -> tuple[tuple[float, float], ...]:
    """The stops and points between them, so that a distance to the line is not the distance to a far stop."""
    out = [points[0]]
    for (a, b), (c, d) in zip(points, points[1:]):
        n = max(1, math.ceil(distance_km(a, b, c, d) / step_km))
        out += [(a + (c - a) * i / n, b + (d - b) * i / n) for i in range(1, n + 1)]
    return tuple(out)


@lru_cache(maxsize=1)
def _load() -> tuple[tuple[Airfield, ...], tuple[tuple[str, float, float], ...]]:
    """(lines, stops) of the whole country without the ones around Gdańsk above, which are kept by hand."""
    try:
        rows = json.loads(DATA.read_text(encoding="utf-8"))["lines"]
    except (OSError, ValueError, KeyError):
        return (), ()
    lines, stops = [], {(54.521, 18.530): "Gdynia", (54.355, 18.644): "Gdańsk", (54.602, 18.232): "Wejherowo"}
    for name, channel, state, points in rows:
        stops.update({(lat, lon): town for town, lat, lon in points})
        path = _along([(lat, lon) for _town, lat, lon in points])
        lines.append(Airfield(f"line:{channel}:{name}", name, "PL", *path[len(path) // 2], False,
                              () if state == "D" else (_ch(channel),),
                              {"D": DIGITAL, "M": MAYBE}.get(state, ""), path))
    return tuple(lines), tuple((town, lat, lon) for (lat, lon), town in stops.items())


def town_near(lat: float, lon: float) -> str:
    """The nearest railway town: what a receiver standing there hears trains around."""
    km, town = min(((distance_km(lat, lon, a, b), t) for t, a, b in _load()[1]), default=(math.inf, ""))
    return town if km <= TOWN_KM else ""


def lines_near(lat: float, lon: float) -> list[tuple[float, Airfield]]:
    """All train channels first (following the voice finds the one in use), then known lines. In the USA and Canada:
    the towns with a receiver for the railway band. [] elsewhere.
    Lines that are or may be digital come last: nothing may ever be heard there."""
    here = airfields_near(lat, lon, 1, 100.0)
    rows = sorted(((x.distance_km(lat, lon), x) for x in (*LINES, *_load()[0])), key=lambda x: x[0])
    if (not here or here[0][1].country != "PL") and rows[0][0] > BORDER_KM:      # Suwałki: a Lithuanian airfield is nearer
        return world.places_near(lat, lon, "rail", world.AAR)
    everything = Airfield("all", N_("All train channels R1–R7"), "PL", lat, lon, False,
                          tuple(_ch(n) for n in CHANNELS), reach_km=ANY_TRAIN_KM)
    rows = [x for x in rows if x[0] <= NEAR_KM]
    digital = [x for x in rows if not x[1].channels][:MAX_DIGITAL]
    heard = [x for x in rows if x[1].channels][:MAX_LINES - len(digital)]
    return [(0.0, everything)] + sorted(heard, key=lambda x: bool(x[1].note)) + digital


# train radio is digital on the whole network, so no receiver there helps: GSM-R (Great Britain, Netherlands) or TETRA
# (Finland). Source: Wikipedia, GSM-R, read on 2026-12-23. Other countries are not listed because it is not known for sure.
DIGITAL_COUNTRIES = frozenset(("GB", "NL", "FI"))


def is_voice(hz: float, name: str = "") -> bool:
    """False for the RADIO-STOP test channel R10."""
    return abs(hz - 150.350e6) > 6000
