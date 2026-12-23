"""Public OpenWebRX and WebSDR receivers from receiverbook.de (v0.0.6), merged with the KiwiSDR list.

receiverbook.de is the directory OpenWebRX receivers register with. Its map page carries the whole list as
a JSON array (``var receivers = [...]``): one entry per site with a label, a GeoJSON point and the site's
receivers, each with ``label``, ``type`` ("OpenWebRX", "WebSDR", "KiwiSDR"), ``url`` and ``version``.

What the list does not say: which bands a receiver covers and how many people listen. Linux Waves does not
ask the receivers for that on its own (no scanning); the finder can ask one receiver when the user clicks it.

Like the KiwiSDR list, it is downloaded only on request and cached (CACHE_MAX_AGE_S) in ~/.cache/linux-waves/.
KiwiSDR entries of receiverbook are skipped: the kiwisdr.com list has their user counts and bands."""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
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

from .directory import CACHE_MAX_AGE_S, FETCH_TIMEOUT_S, MAX_BYTES, MAX_ENTRIES, DirectoryService
from .kiwisdr import ProbeError
from .openwebrx import normalize_url

log = logging.getLogger(__name__)

RECEIVERBOOK_URL = "https://www.receiverbook.de/map"
SOURCE_NAME = "receiverbook.de"
_ARRAY = re.compile(r"var\s+receivers\s*=\s*(\[.*?\])\s*;\s*\n", re.S)
_CTRL = re.compile(r"[\x00-\x1f\x7f⁠-⁯﻿]")
TYPES = {"openwebrx": "openwebrx", "websdr": "websdr"}


def _text(value: object, limit: int = 120) -> str:
    return re.sub(r"\s+", " ", _CTRL.sub(" ", str(value or ""))).strip()[:limit]


def parse_receiverbook(text: str) -> list[PublicReceiver]:
    m = _ARRAY.search(text)
    if not m:
        raise ValueError("no receiver array in the page")
    data = json.loads(m.group(1))
    if not isinstance(data, list):
        raise ValueError("receiver list is not an array")
    out: dict[str, PublicReceiver] = {}
    for site in data[:MAX_ENTRIES]:
        if not isinstance(site, dict):
            continue
        lat = lon = None
        loc = site.get("location")
        coords = loc.get("coordinates") if isinstance(loc, dict) else None
        if isinstance(coords, list) and len(coords) == 2:
            try:
                lo, la = float(coords[0]), float(coords[1])
                if -90 <= la <= 90 and -180 <= lo <= 180 and (abs(la) > 1e-3 or abs(lo) > 1e-3):
                    lat, lon = la, lo
            except (TypeError, ValueError):
                pass
        site_label = _text(site.get("label"))
        for r in site.get("receivers") or []:
            if not isinstance(r, dict):
                continue
            kind = TYPES.get(str(r.get("type", "")).lower())
            if kind is None:
                continue
            try:
                address = normalize_url(str(r.get("url", "")))
            except ValueError:
                continue
            if address in out:
                continue
            name = _text(r.get("label")) or site_label or address
            location = site_label if site_label and site_label != name else ""
            info = ReceiverInfo(name=name, location=location, min_hz=0.0, max_hz=0.0, lat=lat, lon=lon,
                                version=_text(r.get("version"), 40), kind=kind)
            out[address] = PublicReceiver(address=address, info=info, hardware="")
    return list(out.values())


def fetch_receiverbook_sync(url: str = RECEIVERBOOK_URL, timeout: float = FETCH_TIMEOUT_S) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": f"LinuxWaves/{VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:   # noqa: S310 - fixed https URL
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


class ReceiverbookCache:
    """Keeps only the extracted array, not the whole page."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> tuple[float, str] | None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return float(raw["fetched_at"]), str(raw["text"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def save(self, fetched_at: float, text: str) -> None:
        m = _ARRAY.search(text)
        body = f"var receivers = {m.group(1)};\n" if m else text
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".rxbook-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"fetched_at": fetched_at, "source": RECEIVERBOOK_URL, "text": body}, f)
            os.replace(tmp, self.path)
        except OSError:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise


class ReceiverbookService:
    def __init__(self, cache: ReceiverbookCache | None, fetch=fetch_receiverbook_sync, clock=time.time,
                 max_age_s: float = CACHE_MAX_AGE_S) -> None:
        self._cache, self._fetch, self._clock, self._max_age = cache, fetch, clock, max_age_s
        self.downloads = 0

    async def load(self, force: bool = False) -> Directory:
        cached = self._cache.load() if self._cache else None
        now = self._clock()
        if cached and not force and 0 <= now - cached[0] < self._max_age:
            with contextlib.suppress(ValueError):
                return Directory(tuple(parse_receiverbook(cached[1])), cached[0], SOURCE_NAME, from_cache=True)
        try:
            text = await asyncio.to_thread(self._fetch)
            self.downloads += 1
            receivers = parse_receiverbook(text)
        except (ProbeError, ValueError) as exc:
            if cached:
                log.info("receiverbook download failed (%s), using cache", exc)
                with contextlib.suppress(ValueError):
                    return Directory(tuple(parse_receiverbook(cached[1])), cached[0], SOURCE_NAME, from_cache=True)
            if isinstance(exc, ValueError):
                raise ProbeError(_("The receiver list could not be read"), reachable=True) from exc
            raise
        if self._cache:
            try:
                self._cache.save(now, text)
            except OSError as exc:
                log.warning("cannot cache receiverbook: %s", exc)
        return Directory(tuple(receivers), now, SOURCE_NAME)


class CombinedDirectoryService:
    """KiwiSDR (kiwisdr.com via rx.linkfanel.net) + OpenWebRX/WebSDR (receiverbook.de) as one Directory.
    One list failing does not hide the other; only both failing is an error."""

    def __init__(self, kiwi: DirectoryService, book: ReceiverbookService,
                 extra: tuple[PublicReceiver, ...] = (), extra_source: str = "") -> None:
        self.kiwi, self.book, self.extra, self.extra_source = kiwi, book, extra, extra_source

    async def load(self, force: bool = False) -> Directory:
        results = await asyncio.gather(self.kiwi.load(force), self.book.load(force), return_exceptions=True)
        parts = [r for r in results if isinstance(r, Directory)]
        errors = [r for r in results if isinstance(r, BaseException)]
        if not parts:
            raise errors[0]
        for e in errors:
            log.info("one receiver list failed: %s", e)
        receivers: dict[str, PublicReceiver] = {}
        for d in parts:
            for rx in d.receivers:
                receivers.setdefault(rx.address, rx)
        for rx in self.extra:                      # receivers neither list has
            receivers.setdefault(rx.address, rx)
        sources = " + ".join([d.source for d in parts] + ([self.extra_source] if self.extra else []))
        if errors:
            sources += " " + _("(the other list is not available now)")
        return Directory(tuple(receivers.values()), min(d.fetched_at for d in parts), sources,
                         from_cache=all(d.from_cache for d in parts))
