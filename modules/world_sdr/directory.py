"""Public KiwiSDR receiver list.

Source: the machine-readable copy of kiwisdr.com/public published for map tools by the "dyatlov map maker"
project (http://rx.linkfanel.net/kiwisdr_com.js, regenerated every few minutes). kiwisdr.com/public itself
sits behind a browser check, which Linux Waves does not try to get around.

The list is downloaded only when the user asks for it (finder window or map button) and is cached for
CACHE_MAX_AGE_S in ~/.cache/linux-waves/. Downloading the list contacts no receiver: a receiver is contacted
only when the user picks it and presses Connect.

Distances use an approximate home position taken from the system time zone (zone1970.tab), so no location
service and no network lookup is needed."""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import math
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from core.i18n import _
from core.models import Directory, PublicReceiver, ReceiverInfo
from core.version import VERSION

from .kiwisdr import ProbeError, format_address, parse_address

log = logging.getLogger(__name__)

DIRECTORY_URL = "http://rx.linkfanel.net/kiwisdr_com.js"
SOURCE_NAME = "rx.linkfanel.net (kiwisdr.com/public)"
CACHE_MAX_AGE_S = 30 * 60
FETCH_TIMEOUT_S = 20.0
MAX_BYTES = 8 * 1024 * 1024
MAX_ENTRIES = 5000
ZONE_TABLES = ("/usr/share/zoneinfo/zone1970.tab", "/usr/share/zoneinfo/zone.tab")

_GPS = re.compile(r"\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)")
_BANDS = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)")
_CTRL = re.compile(r"[\x00-\x1f\x7f⁠-⁯﻿]")


def _int(value: object) -> int:
    try:
        return max(0, int(str(value).strip()))
    except (TypeError, ValueError):
        return 0


def _text(value: object, limit: int = 120) -> str:
    return re.sub(r"\s+", " ", _CTRL.sub(" ", str(value or ""))).strip()[:limit]


def _json_array(text: str) -> list:
    """The file is JavaScript (`var kiwisdr_com = [ ... ];` with trailing commas); take the JSON array."""
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end <= start:
        raise ValueError("no receiver array")
    body = re.sub(r",(\s*[\]}])", r"\1", text[start:end + 1])
    data = json.loads(body, strict=False)
    if not isinstance(data, list):
        raise ValueError("receiver list is not an array")
    return data


def parse_entry(raw: object) -> PublicReceiver | None:
    if not isinstance(raw, dict):
        return None
    if str(raw.get("offline", "no")).lower() == "yes" or str(raw.get("status", "active")).lower() != "active":
        return None
    try:
        address = format_address(*parse_address(str(raw.get("url", ""))))
    except ValueError:
        return None
    lat = lon = None
    m = _GPS.search(str(raw.get("gps", "")))
    if m:
        la, lo = float(m.group(1)), float(m.group(2))
        if -90 <= la <= 90 and -180 <= lo <= 180 and (abs(la) > 1e-3 or abs(lo) > 1e-3):
            lat, lon = la, lo
    min_hz, max_hz = 0.0, 30_000_000.0
    b = _BANDS.match(str(raw.get("bands", "")))
    if b and float(b.group(2)) > float(b.group(1)):
        min_hz, max_hz = float(b.group(1)), float(b.group(2))
    users, users_max = _int(raw.get("users")), _int(raw.get("users_max"))
    info = ReceiverInfo(name=_text(raw.get("name")) or address, location=_text(raw.get("loc")),
                        users=users, users_max=users_max, min_hz=min_hz, max_hz=max_hz, lat=lat, lon=lon,
                        antenna=_text(raw.get("antenna")), version=_text(raw.get("sw_version"), 40),
                        available=not (users_max and users >= users_max))
    hw = _text(raw.get("sdr_hw"), 80)
    return PublicReceiver(address=address, info=info, hardware=hw)


def parse_directory(text: str) -> list[PublicReceiver]:
    out: dict[str, PublicReceiver] = {}
    for raw in _json_array(text)[:MAX_ENTRIES]:
        rx = parse_entry(raw)
        if rx is not None and rx.address not in out:
            out[rx.address] = rx
    return list(out.values())


# ---------------------------------------------------------------- distance / home position
def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(a)))


def _iso6709(value: str) -> tuple[float, float] | None:
    """'+5215+02100' / '+404251-0740023' -> (lat, lon) in degrees."""
    m = re.fullmatch(r"([+-]\d{2})(\d{2})(\d{2})?([+-]\d{3})(\d{2})(\d{2})?", value)
    if not m:
        return None
    def deg(d, mi, se):
        sign = -1 if d.startswith("-") else 1
        return sign * (abs(int(d)) + int(mi) / 60 + int(se or 0) / 3600)
    return deg(m.group(1), m.group(2), m.group(3)), deg(m.group(4), m.group(5), m.group(6))


def home_from_timezone(tz_id: str, tables: tuple[str, ...] = ZONE_TABLES) -> tuple[float, float] | None:
    """Approximate position of the time zone's main city (e.g. Europe/Warsaw -> 52.25, 21.0)."""
    if not tz_id:
        return None
    for table in tables:
        try:
            lines = Path(table).read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            if line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 3 and parts[2] == tz_id:
                return _iso6709(parts[1])
    return None


def system_timezone() -> str:
    tz = os.environ.get("TZ", "").lstrip(":")
    if tz and "/" in tz and not tz.startswith("/"):
        return tz
    try:
        target = os.path.realpath("/etc/localtime")
        if "/zoneinfo/" in target:
            return target.split("/zoneinfo/", 1)[1]
    except OSError:
        pass
    return ""


# ---------------------------------------------------------------- download + cache
def fetch_directory_sync(url: str = DIRECTORY_URL, timeout: float = FETCH_TIMEOUT_S) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": f"LinuxWaves/{VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:   # noqa: S310 - fixed http URL
            data = resp.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        exc.close()
        raise ProbeError(_("The receiver list answered with HTTP error {code}").format(code=exc.code),
                         reachable=True) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProbeError(_("Cannot download the receiver list: {reason}").format(
            reason=getattr(exc, "reason", exc)), reachable=False) from exc
    if len(data) > MAX_BYTES:
        raise ProbeError(_("The receiver list is unexpectedly large"), reachable=True)
    return data.decode("utf-8", "replace")


class DirectoryCache:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> tuple[float, str] | None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return float(raw["fetched_at"]), str(raw["text"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def save(self, fetched_at: float, text: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".kiwi-dir-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"fetched_at": fetched_at, "source": DIRECTORY_URL, "text": text}, f)
            os.replace(tmp, self.path)
        except OSError:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise


class DirectoryService:
    """Gets the list on request; serves the cache while it is fresh."""

    def __init__(self, cache: DirectoryCache | None, fetch=fetch_directory_sync, clock=time.time,
                 max_age_s: float = CACHE_MAX_AGE_S) -> None:
        self._cache = cache
        self._fetch = fetch
        self._clock = clock
        self._max_age = max_age_s
        self.downloads = 0

    async def load(self, force: bool = False) -> Directory:
        cached = self._cache.load() if self._cache else None
        now = self._clock()
        if cached and not force and 0 <= now - cached[0] < self._max_age:
            try:
                return Directory(tuple(parse_directory(cached[1])), cached[0], SOURCE_NAME, from_cache=True)
            except ValueError:
                pass
        try:
            text = await asyncio.to_thread(self._fetch)
            self.downloads += 1
            receivers = parse_directory(text)
        except (ProbeError, ValueError) as exc:
            if cached:                                     # offline: an older list is better than none
                log.info("receiver list download failed (%s), using cache", exc)
                try:
                    return Directory(tuple(parse_directory(cached[1])), cached[0], SOURCE_NAME, from_cache=True)
                except ValueError:
                    pass
            if isinstance(exc, ValueError):
                raise ProbeError(_("The receiver list could not be read"), reachable=True) from exc
            raise
        if self._cache:
            try:
                self._cache.save(now, text)
            except OSError as exc:
                log.warning("cannot cache the receiver list: %s", exc)
        return Directory(tuple(receivers), now, SOURCE_NAME)


def sort_receivers(items: list[PublicReceiver], key: str, home: tuple[float, float] | None) -> list[PublicReceiver]:
    def dist(r: PublicReceiver) -> float:
        if home is None or r.info.lat is None or r.info.lon is None:
            return math.inf
        return distance_km(home[0], home[1], r.info.lat, r.info.lon)
    if key == "free":
        return sorted(items, key=lambda r: (-r.free, dist(r)))
    if key == "name":
        return sorted(items, key=lambda r: r.info.name.casefold())
    return sorted(items, key=lambda r: (dist(r), -r.free))


def filter_receivers(items: list[PublicReceiver], text: str = "", only_free: bool = False,
                     frequency_khz: float | None = None, kind: str = "") -> list[PublicReceiver]:
    """only_free keeps receivers not known to be full (OpenWebRX lists carry no user counts). A frequency
    filter keeps only receivers known to cover it: lists without bands (receiverbook) do not pass it."""
    t = text.strip().casefold()
    out = []
    for r in items:
        if kind and r.info.kind != kind:
            continue
        if only_free and not (r.free > 0 or (not r.info.users_known and r.info.kind != "kiwisdr")):
            continue
        if frequency_khz is not None and not r.info.min_hz <= frequency_khz * 1000 <= r.info.max_hz:
            continue
        if t and t not in f"{r.info.name} {r.info.location} {r.info.antenna} {r.address}".casefold():
            continue
        out.append(r)
    return out
