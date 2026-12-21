"""One receiver backend for the WORLD SDR tab that speaks both KiwiSDR and OpenWebRX (v0.0.6).

The panel and the app context keep talking to a single ReceiverBackend; this router decides, per address,
which adapter handles it:

1. the public lists say what the address is (receiverbook.de / kiwisdr.com entries carry their type);
2. otherwise the address the user typed is asked for its OpenWebRX ``status.json`` (one HTTP request to the
   receiver the user chose, not a scan); an OpenWebRX answer means OpenWebRX;
3. anything else goes to the KiwiSDR adapter, exactly as before v0.0.6.

Only one adapter is connected at a time."""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from core.contracts import ReceiverBackend
from core.models import ReceiverInfo

from . import openwebrx
from .kiwisdr import KiwiSDRReceiver, format_address, parse_address

log = logging.getLogger(__name__)


def receiver_key(address: str) -> str:
    """Canonical form used for saving and comparing: OpenWebRX URLs stay URLs, KiwiSDR stays host:port."""
    t = (address or "").strip()
    if "://" in t:
        return openwebrx.normalize_url(t)
    return format_address(*parse_address(t))


class ReceiverRouter(ReceiverBackend):
    def __init__(self, kiwi: KiwiSDRReceiver, owrx: openwebrx.OpenWebRXReceiver, *,
                 directory: Callable[[], Any] | None = None) -> None:
        self.kiwi = kiwi
        self.owrx = owrx
        self._directory = directory or (lambda: None)
        self.active: ReceiverBackend = kiwi
        self._turn = 0                            # one per open() and close(): tells an overtaken open() to stop
        self.detections = 0                       # status.json checks made to pick the adapter (tests)

    # ---------------------------------------------------------------- shared attributes
    @property
    def spectrum_enabled(self) -> bool:
        return bool(getattr(self.active, "spectrum_enabled", False))

    @spectrum_enabled.setter
    def spectrum_enabled(self, value: bool) -> None:
        self.kiwi.spectrum_enabled = value
        self.owrx.spectrum_enabled = value

    @property
    def kind(self) -> str:
        return "openwebrx" if self.active is self.owrx else "kiwisdr"

    @property
    def modes(self) -> tuple[str, ...]:
        return self.owrx.modes if self.active is self.owrx else tuple(m for m in self.owrx.modes if m != "WFM")

    @property
    def state(self):
        return self.active.state

    # ---------------------------------------------------------------- choosing the adapter
    def _listed_kind(self, address: str) -> str:
        d = self._directory()
        for rx in getattr(d, "receivers", ()) or ():
            if rx.address == address:
                return rx.info.kind
        return ""

    async def detect(self, address: str) -> str:
        """'openwebrx' or 'kiwisdr' for the address the user chose."""
        kind = self._listed_kind(address.strip())
        if kind in ("openwebrx", "kiwisdr"):
            return kind
        try:
            base = openwebrx.normalize_url(address)
        except ValueError:
            return "kiwisdr"
        self.detections += 1
        try:
            await self.owrx.probe(base)
            return "openwebrx"
        except openwebrx.ProbeError as exc:
            log.info("%s is not OpenWebRX (%s): trying KiwiSDR", base, exc)
            return "kiwisdr"

    # ---------------------------------------------------------------- contract
    async def probe(self, address: str) -> ReceiverInfo:
        backend = self.owrx if await self.detect(address) == "openwebrx" else self.kiwi
        return await backend.probe(address)

    async def open(self, address: str, frequency_khz: float, mode: str) -> None:
        self._turn += 1
        turn = self._turn
        kind = await self.detect(address)
        if turn != self._turn:               # Disconnect or another receiver was clicked meanwhile: the newest wins
            return
        target: ReceiverBackend = self.owrx if kind == "openwebrx" else self.kiwi
        await self.kiwi.close()
        await self.owrx.close()              # both, here: inside target.open() a Disconnect at this point got lost
        if turn != self._turn:
            return
        self.active = target
        if target is self.kiwi and mode not in self.modes:
            mode = "FM"
        await target.open(address, frequency_khz, mode)

    async def tune(self, frequency_khz: float, mode: str) -> None:
        await self.active.tune(frequency_khz, mode)

    async def select_band(self, band_id: str, frequency_khz: float = 0.0, mode: str = "") -> None:
        if self.active is not self.owrx:
            raise ValueError("not an OpenWebRX receiver")
        await self.owrx.select_band(band_id, frequency_khz, mode)

    async def set_spectrum(self, enabled: bool) -> None:
        self.spectrum_enabled = enabled
        await self.active.set_spectrum(enabled)    # type: ignore[attr-defined]

    async def close(self) -> None:
        self._turn += 1
        await self.active.close()
