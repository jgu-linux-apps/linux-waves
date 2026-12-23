"""Receivers checked by hand on 2026-12-23: which of them hear the services of the Listen page, and a few that the
downloaded lists do not have.

A receiver has to be asked for its bands before it can be used. In and near Poland only 4 of about 40 have the railway
band (one more, sdr.sp7pbc.pl in Skierniewice, refuses to switch to it: "This profile is locked"), so asking the nearest ones first mostly wastes the user's time: the ones below are asked first. This is only the
order. What a receiver has now is what it answers when it is asked; nothing here is shown as a fact about today."""
from __future__ import annotations

from core.i18n import N_
from core.models import PublicReceiver, ReceiverInfo

# address as in the lists: the services it had a band for
HEARS: dict[str, frozenset[str]] = {address: frozenset(services.split()) for address, services in {
    "https://sp2sdk.pl/": "rail sea air",                       # Gdynia, 5 places
    "http://gtrproject.ddns.net:8073/": "rail air",             # Marki, 2 places
    "http://192.162.173.26:8073/": "rail air",                  # Krosno, 3 places
    "http://46.232.212.142:8074/": "air",                       # Pagorzyna, 20 places
    "https://sdr-tarnowo-podgorne.tt2.pl/": "air",              # Tarnowo Podgórne, 10 places
}.items()}

# where it stands, in words that fit a sentence: ("free ...", "Listen ...")
WHERE: dict[str, tuple[str, str]] = {
    "https://sp2sdk.pl/": (N_("in Gdynia"), N_("from Gdynia")),
    "http://gtrproject.ddns.net:8073/": (N_("near Warszawa"), N_("from near Warszawa")),
    "http://192.162.173.26:8073/": (N_("in Krosno"), N_("from Krosno")),
    "http://46.232.212.142:8074/": (N_("near Gorlice"), N_("from near Gorlice")),
    "https://sdr-tarnowo-podgorne.tt2.pl/": (N_("near Poznań"), N_("from near Poznań")),
}


def _rx(address: str, name: str, location: str, lat: float, lon: float, kind: str = "openwebrx") -> PublicReceiver:
    return PublicReceiver(address, ReceiverInfo(name=name, location=location, kind=kind, lat=lat, lon=lon))


# public entries of the rx-tx.info receiver table that kiwisdr.com and receiverbook.de lack; each one gave sound,
# except the two in Ukraine: WebSDR works only in a web browser. They were the only public ones there on that day, both for
# the amateur bands only
EXTRA: tuple[PublicReceiver, ...] = (
    _rx("http://192.162.173.26:8073/", "pogoda-podkarpackie.pl", "Krosno, Poland", 49.662, 21.695),
    _rx("http://pmrgorlice.websdr.com.pl/", "PMR & CB Radio", "Gorlice, Poland", 49.664, 21.170),
    _rx("http://pendrol.zapto.org/", "pendrol - CB Sirio GainMaster", "Bogdaniec, Poland", 52.724, 15.056),
    _rx("http://91.201.190.4:8901/", "FAIRS WebSDR Lviv, 6 m", "Lviv, Ukraine", 49.854, 24.042, "websdr"),
    _rx("http://194.44.134.212:8901/", "FAIRS WebSDR, 80 m and 160 m", "Rozvadiv, Ukraine", 49.521, 23.958, "websdr"),
)
EXTRA_SOURCE = "rx-tx.info"
