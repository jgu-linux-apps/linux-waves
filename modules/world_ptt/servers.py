"""Mumble servers to choose from, and the UDP ping that shows how many people are on each.

The official public list (publist.mumble.info) only answers the Mumble client itself, so Linux Waves ships
a short list of servers that were checked by hand (open without a password on 2026-12-19; map positions are
the operator's city, approximate) and lets the
user add any other address. Nothing is scanned: only the servers on this list (and those the user added)
are pinged, and only when the user opens the server finder. The ping is the same 12-byte UDP request the
official client sends for its server list; it reveals nothing about the user."""
from __future__ import annotations

import asyncio
import contextlib
import os
import time
from collections.abc import Iterable

from core.models import DEFAULT_FRN_PORT, DEFAULT_MUMBLE_PORT, Community, Protocol, ServerStatus, VoiceServer

from . import mumble_proto as mp

PING_TIMEOUT_S = 2.5
PING_TRIES = 2

GAMETRACKER_PL = "https://www.gametracker.com/search/mumble/PL/"
FRN_GATEWAYS = "https://freeradionetwork.eu/NetworkStatus/GatewayList.xml"
G, H, CB, PMR = Community.GENERAL, Community.HAM, Community.CB, Community.PMR

# Every entry was checked on 2026-12-19: Mumble ones by UDP ping and a login without a password, FRN ones
# by a TCP connection to the FRN port and their entry in the official FRN gateway list.
BUILTIN_SERVERS: tuple[VoiceServer, ...] = (
    # ---- Poland
    VoiceServer("gridofshadows.pl", name="Siatka Cieni (FRN ↔ Mumble)", country="PL", builtin=True,
                tags=("pmr",), community=PMR, category="pl-chat", language="pl", rf_linked=True,
                source="https://gridofshadows.pl/",
                description="Polish Free Radio Network 'Siatka Cieni': PMR446 radio gateways across Poland. The "
                            "Siatka_cieni room carries the network live; what you say there may be sent on air "
                            "by the gateways. Rules: gridofshadows.pl/regulamin.htm."),
    VoiceServer("polska.frn-polska.com.pl", DEFAULT_FRN_PORT, name="FRN Polska — sieć C B", country="PL",
                builtin=True, tags=("cb",), community=CB, category="pl-cb", language="pl",
                protocol=Protocol.FRN, rf_linked=True, source=FRN_GATEWAYS, net="C B",
                description="The largest Polish internet CB network: dozens of CB and PMR radio gateways "
                            "(net 'C B'). FRN protocol: needs a free FRN account (registration by e-mail); "
                            "what you say goes on air through the gateways."),
    VoiceServer("gridofshadows.pl", DEFAULT_FRN_PORT, name="Siatka Cieni — FRN", country="PL", builtin=True,
                tags=("pmr",), community=PMR, category="pl-chat", language="pl", protocol=Protocol.FRN,
                rf_linked=True, source="https://gridofshadows.pl/", net="Siatka cieni",
                description="The FRN side of 'Siatka Cieni' (net 'Siatka cieni', about 30 PMR446 gateways). "
                            "Needs a free FRN account; what you say goes on air. Rules: "
                            "gridofshadows.pl/regulamin.htm."),
    VoiceServer("waw.zlomformatyk.pl", name="Złomformatyk.pl Voice HQ", country="PL", builtin=True,
                tags=("general",), community=G, category="pl-general", language="pl", source=GAMETRACKER_PL,
                description="Polish community server (gamers); usually quiet.",
                lat=52.23, lon=21.01, city="Warszawa"),
    # ---- Europe
    VoiceServer("mumble.f4iaa.fr", name="Digital Ham Radio Spirit", country="FR", builtin=True,
                tags=("ham",), community=H, category="eu-chat", language="fr", rf_linked=True,
                source="https://www.f4iaa.fr/",
                description="French radio amateurs. Use your callsign as the name; some rooms are linked "
                            "to real transmitters.", lat=48.86, lon=2.35, city="France"),
    # ---- World
    VoiceServer("mumble.talkkonnect.com", name="talkkonnect community", country="TH", builtin=True,
                tags=("ham",), community=H, category="world-chat", language="en",
                source="https://github.com/talkkonnect/talkkonnect",
                description="International walkie-talkie and radio gateway community; HAM-CB room.",
                lat=13.75, lon=100.50, city="Bangkok"),
    VoiceServer("mumble.disroot.org", name="Disroot", country="NL", builtin=True, tags=("general",),
                community=G, category="world-01", language="en", source="https://disroot.org/en/services/audio",
                description="Open community server of the Disroot collective; many small rooms, "
                            "anyone may join.", lat=52.37, lon=4.90, city="Amsterdam"),
    VoiceServer("mumble.fsf.org", name="Free Software Foundation", country="US", builtin=True,
                tags=("community",), community=G, category="world-01", language="en",
                source="https://mumble.fsf.org/",
                description="FSF's server; the 'Free Space' room is open for everyone.",
                lat=42.36, lon=-71.06, city="Boston"),
    VoiceServer("mumble.freifunk.net", name="Freifunk", country="DE", builtin=True, tags=("general",),
                community=G, category="world-01", language="de", source="https://freifunk.net/",
                description="German community network Freifunk; regional rooms, mostly German.",
                lat=52.52, lon=13.40, city="Berlin"),
    VoiceServer("mumble.debian.net", name="Debian", country="", builtin=True, tags=("community",),
                community=G, category="world-01", language="en", source="https://wiki.debian.org/Mumble",
                description="Debian project's server; often empty."),
    VoiceServer("mumble.emacsconf.org", name="EmacsConf", country="", builtin=True, tags=("community",),
                community=G, category="world-01", language="en", source="https://emacsconf.org/",
                description="Server of the EmacsConf conference; the Lobby room is for general chat."),
)


def parse_address(text: str) -> tuple[str, int]:
    """'host', 'host:port', 'mumble://host:port/...' or '[v6]:port' -> (host, port). Raises ValueError."""
    t = (text or "").strip()
    if t.lower().startswith("mumble://"):
        t = t[9:]
    if "@" in t:                                   # mumble://user@host
        t = t.split("@", 1)[1]
    t = t.split("/", 1)[0].split("?", 1)[0]
    port = DEFAULT_MUMBLE_PORT
    if t.startswith("["):
        host, _, rest = t[1:].partition("]")
        if rest.startswith(":"):
            port = int(rest[1:])
    elif t.count(":") == 1:
        host, _, p = t.partition(":")
        port = int(p)
    else:
        host = t
    host = host.strip().lower()
    if not host or any(c.isspace() for c in host) or not 0 < port < 65536:
        raise ValueError("invalid address")
    return host, port


class _PingProtocol(asyncio.DatagramProtocol):
    def __init__(self, ident: bytes, done: asyncio.Future) -> None:
        self.ident, self.done = ident, done

    def datagram_received(self, data: bytes, _addr) -> None:
        with contextlib.suppress(mp.ProtocolError):
            reply = mp.parse_ping_reply(data)
            if reply[1] == self.ident and not self.done.done():
                self.done.set_result(reply)

    def error_received(self, exc: Exception) -> None:
        if not self.done.done():
            self.done.set_exception(exc)


async def ping_server(server: VoiceServer, timeout_s: float = PING_TIMEOUT_S, tries: int = PING_TRIES) -> ServerStatus:
    loop = asyncio.get_running_loop()
    for _ in range(max(1, tries)):
        ident = os.urandom(8)
        done: asyncio.Future = loop.create_future()
        transport = None
        try:
            transport, _ = await asyncio.wait_for(loop.create_datagram_endpoint(
                lambda: _PingProtocol(ident, done), remote_addr=(server.host, server.port)), timeout_s)
            start = time.monotonic()
            transport.sendto(mp.ping_request(ident))
            version, _id, users, max_users, _bw = await asyncio.wait_for(done, timeout_s)
            return ServerStatus(server.address, True, users, max_users,
                                int((time.monotonic() - start) * 1000), version)
        except (OSError, asyncio.TimeoutError):
            continue
        finally:
            if transport is not None:
                transport.close()
    return ServerStatus(server.address, False)


async def check_tcp(server: VoiceServer, timeout_s: float = PING_TIMEOUT_S) -> ServerStatus:
    """Servers Linux Waves cannot talk to (FRN): only whether the port accepts a connection, closed at once.
    No user count: that would need the FRN login."""
    t0 = time.monotonic()
    try:
        _r, w = await asyncio.wait_for(asyncio.open_connection(server.host, server.port), timeout_s)
    except (OSError, asyncio.TimeoutError):
        return ServerStatus(server.address, False)
    w.close()
    with contextlib.suppress(Exception):
        await w.wait_closed()
    return ServerStatus(server.address, True, ping_ms=int((time.monotonic() - t0) * 1000), version="FRN")


async def ping_all(servers: Iterable[VoiceServer], timeout_s: float = PING_TIMEOUT_S) -> dict[str, ServerStatus]:
    servers = list(servers)
    results = await asyncio.gather(*(ping_server(s, timeout_s) if s.protocol is Protocol.MUMBLE
                                     else check_tcp(s, timeout_s) for s in servers))
    return {r.address: r for r in results}
