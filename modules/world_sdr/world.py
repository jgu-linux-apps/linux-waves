"""Ships and trains outside Poland (v0.0.13): what can be heard around the public receivers that have the band.

There is no free list of the channels of every port and railway line, and none is needed: marine VHF channels are the
same all over the world (ITU Radio Regulations, Appendix 18), and the railways of the USA and Canada share one channel plan
(AAR, 160.215-161.565 MHz every 15 kHz). So a place here is a receiver's town, never a claim about a port or a line.
Which receivers have the bands: data/world_receivers.json, read from their public status pages on the date in it. What
a receiver has now is what it answers when it is asked."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

from core.i18n import N_

from .airfields import AirChannel, Airfield
from .listen import DATA, distance_km

NEAR_KM = 300.0
MAX_PLACES = 6
HERE = "rx:"                   # start of the ident of such a place

SHIPS, PORT = N_("Ships between themselves"), N_("Port and ships")
# single-frequency channels only: on the others the coast station talks on another frequency
MARINE = tuple(AirChannel(mhz, f"CH{n}", who) for n, mhz, who in (
    (16, 156.800, N_("Distress and calling")), (12, 156.600, PORT), (14, 156.700, PORT), (11, 156.550, PORT),
    (13, 156.650, N_("Bridge to bridge")), (10, 156.500, PORT), (9, 156.450, PORT), (6, 156.300, SHIPS), (8, 156.400, SHIPS),
    (67, 156.375, PORT), (68, 156.425, PORT), (69, 156.475, PORT), (71, 156.575, PORT), (72, 156.625, SHIPS),
    (73, 156.675, PORT), (74, 156.725, PORT), (77, 156.875, SHIPS)))
AAR = tuple(AirChannel(round(160.110 + 0.015 * n, 3), f"CH{n}", N_("train radio")) for n in range(7, 98))


@dataclass(frozen=True)
class Known:
    lat: float
    lon: float
    town: str
    country: str
    services: frozenset[str]


@lru_cache(maxsize=1)
def receivers() -> dict[str, Known]:
    try:
        rows = json.loads((DATA / "world_receivers.json").read_text(encoding="utf-8"))["receivers"]
    except (OSError, ValueError, KeyError):
        return {}
    return {address: Known(lat, lon, town, country, frozenset(services.split()))
            for address, lat, lon, town, country, services in rows}


def hears(address: str, service: str) -> bool:
    rx = receivers().get(address)
    return rx is not None and service in rx.services


def place_of(address: str) -> str:
    """'Hamburg, DE', or '' when unknown."""
    rx = receivers().get(address)
    return ", ".join(x for x in (rx.town, rx.country) if x) if rx else ""


def places_near(lat: float, lon: float, service: str, channels: tuple[AirChannel, ...]) -> list[tuple[float, Airfield]]:
    """Towns with a receiver for the service, nearest first; one row per town."""
    out: dict[str, tuple[float, Airfield]] = {}
    rows = sorted(((distance_km(lat, lon, r.lat, r.lon), a, r) for a, r in receivers().items() if service in r.services),
                  key=lambda x: x[:2])
    for km, address, r in rows:
        if km > NEAR_KM or len(out) >= MAX_PLACES:
            break
        name = place_of(address)
        if name and name not in out:
            out[name] = (km, Airfield(f"{HERE}{service}:{name}", name, r.country, r.lat, r.lon, False, channels))
    return list(out.values())
