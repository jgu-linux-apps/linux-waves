"""Demonstration content. Every name, number and position below is made up for the v0.0.1 prototype.
Station positions are example city coordinates, never the user's location."""
from __future__ import annotations

from core.models import Channel, ChannelKind, Link, Station, StationKind, User, UserStatus

CHANNELS: tuple[Channel, ...] = (
    Channel("world-01", "WORLD 01", ChannelKind.PUBLIC, 245, "Global • Public • Voice"),
    Channel("europe-01", "EUROPE 01", ChannelKind.PUBLIC, 128, "Europe • Public • Voice"),
    Channel("poland-01", "POLAND 01", ChannelKind.PUBLIC, 67, "Poland • Public • Voice"),
    Channel("usa-01", "USA 01", ChannelKind.PUBLIC, 93, "USA • Public • Voice"),
    Channel("asia-01", "ASIA 01", ChannelKind.PUBLIC, 74, "Asia • Public • Voice"),
    Channel("dx-chat", "DX CHAT", ChannelKind.PUBLIC, 121, "Long distance • Public • Voice"),
    Channel("my-group", "My Group", ChannelKind.PRIVATE, 12, "Private • Voice"),
    Channel("family-radio", "Family Radio", ChannelKind.PRIVATE, 3, "Private • Voice"),
    Channel("team-alpha", "Team Alpha", ChannelKind.PRIVATE, 7, "Private • Voice"),
    Channel("cq-dx", "CQ DX", ChannelKind.PUBLIC, 58, "DX calls • Public • Voice"),
    Channel("ham-radio", "Ham Radio", ChannelKind.PUBLIC, 44, "Amateur radio • Public • Voice"),
)

USERS: tuple[User, ...] = (
    User("RadioPoland", "PL", UserStatus.RX),
    User("DX_Hunter", "GB", UserStatus.IDLE),
    User("Station_047", "CZ", UserStatus.IDLE),
    User("Nordic_Wave", "NO", UserStatus.IDLE),
    User("Pacific_Ops", "JP", UserStatus.IDLE),
    User("Delta_Echo", "DE", UserStatus.IDLE),
)

STATIONS: tuple[Station, ...] = (
    # internet PTT stations
    Station("ptt-nyc", "New York", StationKind.PTT, 40.71, -74.01, "New York", "US", 3, "WORLD 01 • voice"),
    Station("ptt-sfo", "San Francisco", StationKind.PTT, 37.77, -122.42, "San Francisco", "US", 2, "USA 01"),
    Station("ptt-chi", "Chicago", StationKind.PTT, 41.88, -87.63, "Chicago", "US", 1, "USA 01"),
    Station("ptt-mex", "Mexico City", StationKind.PTT, 19.43, -99.13, "Mexico City", "MX", 1, "WORLD 01"),
    Station("ptt-bog", "Bogotá", StationKind.PTT, 4.71, -74.07, "Bogotá", "CO", 1, "DX CHAT"),
    Station("ptt-sao", "São Paulo", StationKind.PTT, -23.55, -46.63, "São Paulo", "BR", 4, "WORLD 01"),
    Station("ptt-bue", "Buenos Aires", StationKind.PTT, -34.60, -58.38, "Buenos Aires", "AR", 2, "DX CHAT"),
    Station("ptt-lon", "London", StationKind.PTT, 51.51, -0.13, "London", "GB", 5, "EUROPE 01"),
    Station("ptt-waw", "Warsaw", StationKind.PTT, 52.23, 21.01, "Warsaw", "PL", 6, "POLAND 01"),
    Station("ptt-ber", "Berlin", StationKind.PTT, 52.52, 13.40, "Berlin", "DE", 3, "EUROPE 01"),
    Station("ptt-mad", "Madrid", StationKind.PTT, 40.42, -3.70, "Madrid", "ES", 2, "EUROPE 01"),
    Station("ptt-osl", "Oslo", StationKind.PTT, 59.91, 10.75, "Oslo", "NO", 1, "EUROPE 01"),
    Station("ptt-cai", "Cairo", StationKind.PTT, 30.04, 31.24, "Cairo", "EG", 1, "WORLD 01"),
    Station("ptt-lag", "Lagos", StationKind.PTT, 6.52, 3.38, "Lagos", "NG", 2, "WORLD 01"),
    Station("ptt-nbo", "Nairobi", StationKind.PTT, -1.29, 36.82, "Nairobi", "KE", 1, "DX CHAT"),
    Station("ptt-jnb", "Johannesburg", StationKind.PTT, -26.20, 28.05, "Johannesburg", "ZA", 2, "WORLD 01"),
    Station("ptt-dxb", "Dubai", StationKind.PTT, 25.20, 55.27, "Dubai", "AE", 2, "ASIA 01"),
    Station("ptt-del", "Delhi", StationKind.PTT, 28.61, 77.21, "Delhi", "IN", 3, "ASIA 01"),
    Station("ptt-bkk", "Bangkok", StationKind.PTT, 13.76, 100.50, "Bangkok", "TH", 1, "ASIA 01"),
    Station("ptt-sin", "Singapore", StationKind.PTT, 1.35, 103.82, "Singapore", "SG", 2, "ASIA 01"),
    Station("ptt-pek", "Beijing", StationKind.PTT, 39.90, 116.41, "Beijing", "CN", 2, "ASIA 01"),
    Station("ptt-tyo", "Tokyo", StationKind.PTT, 35.68, 139.69, "Tokyo", "JP", 4, "ASIA 01"),
    Station("ptt-syd", "Sydney", StationKind.PTT, -33.87, 151.21, "Sydney", "AU", 2, "DX CHAT"),
    Station("ptt-mow", "Moscow", StationKind.PTT, 55.76, 37.62, "Moscow", "RU", 1, "EUROPE 01"),
    # web SDR receivers (example positions only)
    Station("sdr-twente", "SDR Netherlands", StationKind.SDR, 52.24, 6.85, "Enschede", "NL", 0,
            "HF receiver 0-30 MHz (example)"),
    Station("sdr-krk", "SDR Kraków", StationKind.SDR, 50.06, 19.94, "Kraków", "PL", 0, "HF receiver (example)"),
    Station("sdr-bos", "SDR Boston", StationKind.SDR, 42.36, -71.06, "Boston", "US", 0, "HF receiver (example)"),
    Station("sdr-den", "SDR Denver", StationKind.SDR, 39.74, -104.99, "Denver", "US", 0, "HF receiver (example)"),
    Station("sdr-cpt", "SDR Cape Town", StationKind.SDR, -33.92, 18.42, "Cape Town", "ZA", 0,
            "HF receiver (example)"),
    Station("sdr-akl", "SDR Auckland", StationKind.SDR, -36.85, 174.76, "Auckland", "NZ", 0,
            "HF receiver (example)"),
    Station("sdr-sap", "SDR Sapporo", StationKind.SDR, 43.06, 141.35, "Sapporo", "JP", 0, "HF receiver (example)"),
    Station("sdr-rey", "SDR Reykjavík", StationKind.SDR, 64.15, -21.94, "Reykjavík", "IS", 0,
            "HF receiver (example)"),
    Station("sdr-hnl", "SDR Honolulu", StationKind.SDR, 21.31, -157.86, "Honolulu", "US", 0,
            "HF receiver (example)"),
)

# Illustrative lines only: they do not represent real network connections.
LINKS: tuple[Link, ...] = tuple(Link(a, b) for a, b in (
    ("ptt-nyc", "ptt-lon"), ("ptt-nyc", "ptt-sao"), ("ptt-nyc", "ptt-sfo"), ("ptt-sfo", "ptt-tyo"),
    ("ptt-lon", "ptt-waw"), ("ptt-waw", "ptt-del"), ("ptt-ber", "ptt-cai"), ("ptt-cai", "ptt-jnb"),
    ("ptt-lag", "ptt-sao"), ("ptt-del", "ptt-sin"), ("ptt-sin", "ptt-syd"), ("ptt-tyo", "ptt-pek"),
    ("ptt-dxb", "ptt-nbo"), ("ptt-mad", "ptt-bog"), ("ptt-waw", "ptt-mow"), ("ptt-pek", "ptt-bkk"),
))
