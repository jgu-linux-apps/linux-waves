"""Ports and marine VHF (v0.0.8). FM, listening only. Polish ports with their working channels; elsewhere the towns with a
receiver near the coast and the channels that are the same everywhere (world.py).

Sources (checked 2026-12-21):
 - Gdańsk, Gdynia, Elbląg, Nowy Świat, Władysławowo, Hel, Jastarnia, Ustka, Łeba: port regulations of the Maritime
   Office in Gdynia (consolidated text, state of 3 May 2024), §§ 103, 122, 138, 139, 146, 148, 154a, 154k-m.
 - Świnoujście, Szczecin, Dziwnów, Trzebież: port regulations of the Maritime Office in Szczecin, Dz. Urz. Woj.
   Zachodniopomorskiego 2023 poz. 2321.
 - VTS Zatoka: contact list of the Port of Gdańsk (ISPS); SAR channel 11: sar.gov.pl (MRCK Gdynia).
Kołobrzeg and Darłowo are left out: the regulations name no channel number for them."""
from __future__ import annotations

from core.i18n import N_

from . import world
from .airfields import AirChannel, Airfield
from .listen import distance_km

NEAR_KM = 250.0
RECEIVER_KM = 60.0         # VHF from a ship or a harbour office: about the horizon of a good antenna


def marine_mhz(channel: int) -> float:
    """Ship-side (simplex) frequency of a marine VHF channel, ITU-R M.1084 / RR Appendix 18."""
    if 1 <= channel <= 28:
        return round(156.0 + 0.05 * channel, 3)
    if 60 <= channel <= 88:
        return round(156.025 + 0.05 * (channel - 60), 3)
    raise ValueError(channel)


def _port(ident: str, name: str, lat: float, lon: float, *channels: tuple[int, str]) -> Airfield:
    return Airfield(ident, name, "PL", lat, lon, False,
                    tuple(AirChannel(marine_mhz(n), f"CH{n}", who) for n, who in channels))


CONTROL = N_("Harbour master")
VTS = N_("Vessel traffic service (VTS)")
DISTRESS = N_("Distress and calling")

PORTS: tuple[Airfield, ...] = (
    _port("gdansk", "Gdańsk", 54.400, 18.670, (14, CONTROL)),
    _port("gdynia", "Gdynia", 54.533, 18.550, (12, CONTROL)),
    _port("gulf", N_("Gulf of Gdańsk"), 54.530, 18.750, (71, VTS), (16, DISTRESS), (11, N_("Sea rescue (SAR)"))),
    _port("hel", "Hel, Jastarnia", 54.603, 18.800, (10, N_("Harbour office"))),
    _port("wladyslawowo", "Władysławowo", 54.797, 18.418, (10, CONTROL)),
    _port("nowyswiat", "Nowy Świat", 54.354, 19.310, (68, N_("Harbour master and lock"))),
    _port("elblag", "Elbląg", 54.166, 19.390, (10, CONTROL), (71, N_("Yachts"))),
    _port("leba", "Łeba", 54.765, 17.550, (12, CONTROL)),
    _port("ustka", "Ustka", 54.588, 16.855, (12, CONTROL)),
    _port("swinoujscie", "Świnoujście", 53.910, 14.260, (12, VTS), (74, CONTROL), (10, N_("Harbour office")),
          (16, DISTRESS)),
    _port("szczecin", "Szczecin", 53.430, 14.580, (69, VTS), (11, CONTROL)),
    _port("dziwnow", "Dziwnów", 54.020, 14.730, (10, CONTROL)),
    _port("trzebiez", "Trzebież", 53.660, 14.520, (71, CONTROL)),
)


def ports_near(lat: float, lon: float, limit: int = 12) -> list[tuple[float, Airfield]]:
    rows = [(distance_km(lat, lon, p.lat, p.lon), p) for p in PORTS]
    rows = [x for x in rows if x[0] <= NEAR_KM]
    rows += [(km, f) for km, f in world.places_near(lat, lon, "sea", world.MARINE)
             if all(distance_km(f.lat, f.lon, p.lat, p.lon) > RECEIVER_KM for p in PORTS)]
    return sorted(rows, key=lambda x: x[0])[:limit]


def is_voice(hz: float, name: str = "") -> bool:
    """False for ship data: AIS and digital selective calling (channel 70)."""
    return not (161.96e6 <= hz <= 162.04e6 or abs(hz - 156.525e6) < 6000
                or any(w in name.casefold().split() for w in ("ais", "dsc")))
