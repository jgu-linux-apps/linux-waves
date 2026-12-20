"""Server catalogue: filters and grouping by region/category for the server finder and the POLISH RADIO
COMMUNITY section. Pure data (no GTK, no network) so it is tested directly.

Categories (core.models.SERVER_CATEGORIES) are logical places; an empty one means no verified server of
that kind is known yet, never that one is made up."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from core.models import (CATEGORY_BY_ID, DEFAULT_USER_CATEGORY, SERVER_CATEGORIES, Community, Region,
                         ServerCategory, ServerStatus, VoiceServer)

ALL = ""


@dataclass(frozen=True)
class CatalogFilter:
    country: str = ALL           # ISO code, ALL = any
    language: str = ALL
    community: str = ALL         # Community value
    access: str = ALL            # "public" / "private"
    reachable_only: bool = False
    with_people: bool = False
    text: str = ""

    @property
    def active(self) -> bool:
        return self != CatalogFilter()


def matches(srv: VoiceServer, f: CatalogFilter, status: ServerStatus | None = None) -> bool:
    if f.country and srv.country != f.country:
        return False
    if f.language and srv.language != f.language:
        return False
    if f.community and srv.community.value != f.community:
        return False
    if f.access == "public" and not srv.public:
        return False
    if f.access == "private" and srv.public:
        return False
    if f.reachable_only and not (status is not None and status.online):
        return False
    if f.with_people and not (status is not None and status.online and status.users > 0):
        return False
    if f.text:
        hay = " ".join((srv.title, srv.host, srv.description, srv.city)).casefold()
        if f.text.casefold().strip() not in hay:
            return False
    return True


def filter_servers(servers: Iterable[VoiceServer], f: CatalogFilter,
                   status: Mapping[str, ServerStatus] | None = None) -> list[VoiceServer]:
    status = status or {}
    return [s for s in servers if matches(s, f, status.get(s.address))]


def sort_servers(servers: Iterable[VoiceServer], status: Mapping[str, ServerStatus]) -> list[VoiceServer]:
    """People first, then reachable, then silent; the catalogue order otherwise (stable)."""
    def key(s: VoiceServer):
        st = status.get(s.address)
        return (not (st is not None and st.online), -(st.users if st is not None else 0))
    return sorted(servers, key=key)


def category_of(srv: VoiceServer) -> ServerCategory:
    return CATEGORY_BY_ID.get(srv.category) or CATEGORY_BY_ID[DEFAULT_USER_CATEGORY]


def group(servers: Iterable[VoiceServer]) -> list[tuple[ServerCategory, list[VoiceServer]]]:
    """Every category in catalogue order with its servers (possibly none)."""
    by: dict[str, list[VoiceServer]] = {c.id: [] for c in SERVER_CATEGORIES}
    for s in servers:
        by[category_of(s).id].append(s)
    return [(c, by[c.id]) for c in SERVER_CATEGORIES]


def regions() -> list[Region]:
    return [Region.POLAND, Region.EUROPE, Region.WORLD, Region.PRIVATE]


def countries(servers: Iterable[VoiceServer]) -> list[str]:
    """Countries present, Poland first, then alphabetical."""
    found = {s.country for s in servers if s.country}
    return sorted(found, key=lambda c: (c != "PL", c))


def languages(servers: Iterable[VoiceServer]) -> list[str]:
    found = {s.language for s in servers if s.language}
    return sorted(found, key=lambda c: (c != "pl", c))


def communities() -> list[Community]:
    return [Community.CB, Community.PMR, Community.HAM, Community.GENERAL]


def pick(servers: Iterable[VoiceServer], addresses: Iterable[str]) -> list[VoiceServer]:
    """Servers for the given addresses, in that order (favourites, recent); unknown ones skipped."""
    by = {s.address: s for s in servers}
    return [by[a] for a in addresses if a in by]
