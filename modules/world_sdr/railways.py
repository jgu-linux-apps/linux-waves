"""Polish railway radio near the user (v0.0.8): analogue train channels R1-R7, 150 MHz, FM. Listening only.

Sources (checked 2026-12-21):
 - Channel frequencies: the same R1-R8 values in transportszynowy.pl, radioreference.com (db/aid/9877),
   radioszynka.pl and czestotliwosci.pl.tl. The SKM r-5 instruction (14 Nov 2024) confirms the numbering: train
   channels 1-7, rescue channel 8, test channel 10.
 - Channel per line around Gdańsk: czestotliwosci.pl.tl and an older PKP list, kept by hobbyists and undated.
 - GSM-R (digital, cannot be heard with a receiver like this) in full use since 14 Dec 2025 on line 9 Mleczewo -
   Gdańsk, 202 Gdańsk - Gdynia and 260 Pszczółki - Pruszcz (PKP PLK, via telepolis.pl); on the PKM lines 248 and
   253 per instruction PKM-04 (9 April 2025)."""
from __future__ import annotations

from core.i18n import N_

from .airfields import AirChannel, Airfield, airfields_near
from .listen import distance_km

NEAR_KM = 120.0
RECEIVER_KM = 50.0
CHANNELS = {1: 150.100, 2: 150.150, 3: 150.225, 4: 150.325, 5: 150.375, 6: 150.450, 7: 150.575, 8: 150.500}
TRAIN = N_("train radio")
RESCUE = N_("rescue")
DIGITAL = N_("digital GSM-R, cannot be heard")


def _ch(n: int) -> AirChannel:
    return AirChannel(CHANNELS[n], f"R{n}", RESCUE if n == 8 else TRAIN)


def _line(ident: str, name: str, lat: float, lon: float, *channels: int, note: str = "") -> Airfield:
    return Airfield(ident, name, "PL", lat, lon, False, tuple(_ch(n) for n in channels), note)


LINES: tuple[Airfield, ...] = (
    _line("wejherowo", "Gdynia – Rumia – Reda – Wejherowo", 54.570, 18.390, 6),
    _line("skm", "SKM Gdańsk – Gdynia", 54.440, 18.560, 6, note=N_("may be digital by now")),
    _line("hel", "Reda – Puck – Hel", 54.720, 18.410, 1),
    _line("koscierzyna", "Gdynia – Osowa – Kościerzyna", 54.430, 18.440, 4),
    _line("lebork", "Wejherowo – Lębork – Słupsk", 54.590, 18.000, 3),
    _line("kartuzy", "Pruszcz Gdański – Kartuzy", 54.300, 18.400, 2),
    _line("elblag", "Malbork – Elbląg", 54.090, 19.200, 2),
    _line("main", "Tczew – Gdańsk – Gdynia", 54.350, 18.640, note=DIGITAL),
    _line("pkm", "PKM Gdańsk Wrzeszcz – Osowa", 54.380, 18.530, note=DIGITAL),
)


def lines_near(lat: float, lon: float) -> list[tuple[float, Airfield]]:
    """All train channels first (following the voice finds the one in use), then known lines; [] outside Poland."""
    here = airfields_near(lat, lon, 1, 100.0)
    if not here or here[0][1].country != "PL":
        return []
    everything = Airfield("all", N_("All train channels R1–R7"), "PL", lat, lon, False,
                          tuple(_ch(n) for n in CHANNELS))
    rows = [(distance_km(lat, lon, x.lat, x.lon), x) for x in LINES]
    return [(0.0, everything)] + sorted((x for x in rows if x[0] <= NEAR_KM), key=lambda x: (not x[1].channels, x[0]))


def is_voice(hz: float, name: str = "") -> bool:
    """False for the RADIO-STOP test channel R10."""
    return abs(hz - 150.350e6) > 6000
