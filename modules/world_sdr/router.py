"""One receiver backend for the WORLD SDR tab that speaks both KiwiSDR and OpenWebRX (v0.0.6).

The panel and the app context keep talking to a single ReceiverBackend; this router decides, per address,
which adapter handles it:

1. the public lists say what the address is (receiverbook.de / kiwisdr.com entries carry their type);
2. otherwise the address the user typed is asked for its OpenWebRX ``status.json`` (one HTTP request to the
   receiver the user chose, not a scan); an OpenWebRX answer means OpenWebRX;
3. anything else goes to the KiwiSDR adapter, exactly as before v0.0.6.

``usb://0`` is the user's own USB receiver (usb.py): recognised by its address, never looked for on the network.

Only one adapter is connected at a time."""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from core.contracts import ReceiverBackend
from core.models import ReceiverInfo

from . import openwebrx, usb
from .kiwisdr import KiwiSDRReceiver, format_address, parse_address

log = logging.getLogger(__name__)


def receiver_key(address: str) -> str:
    """Canonical form used for saving and comparing: OpenWebRX URLs stay URLs, KiwiSDR stays host:port."""
    t = (address or "").strip()
    if usb.is_usb(t):
        return usb.usb_address(usb.device_index(t))
    if "://" in t:
        return openwebrx.normalize_url(t)
    return format_address(*parse_address(t))


class ReceiverRouter(ReceiverBackend):
    def __init__(self, kiwi: KiwiSDRReceiver, owrx: openwebrx.OpenWebRXReceiver, *,
                 directory: Callable[[], Any] | None = None, own: usb.UsbReceiver | None = None) -> None:
        self.kiwi = kiwi
        self.owrx = owrx
        self.own = own                            # the user's USB receiver, None: not built in (tests)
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
        if self.own is not None:
            self.own.spectrum_enabled = value

    @property
    def kind(self) -> str:
        return "openwebrx" if self.active is self.owrx else "usb" if self.active is self.own else "kiwisdr"

    @property
    def modes(self) -> tuple[str, ...]:
        if self.active in (self.owrx, self.own):
            return self.active.modes      # type: ignore[attr-defined]
        return tuple(m for m in self.owrx.modes if m != "WFM")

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
        """'openwebrx', 'kiwisdr' or 'usb' for the address the user chose."""
        if self.own is not None and usb.is_usb(address):
            return "usb"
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
    def _backend(self, kind: str) -> ReceiverBackend:
        return self.owrx if kind == "openwebrx" else self.own if kind == "usb" and self.own is not None else self.kiwi

    async def probe(self, address: str) -> ReceiverInfo:
        return await self._backend(await self.detect(address)).probe(address)

    async def open(self, address: str, frequency_khz: float, mode: str) -> None:
        self._turn += 1
        turn = self._turn
        kind = await self.detect(address)
        if turn != self._turn:               # Disconnect or another receiver was clicked meanwhile: the newest wins
            return
        target = self._backend(kind)
        await self.kiwi.close()
        if self.own is not None:
            await self.own.close()
        await self.owrx.close()              # all, here: inside target.open() a Disconnect at this point got lost
        if turn != self._turn:
            return
        self.active = target
        if target is self.kiwi and mode not in self.modes:
            mode = "FM"
        await target.open(address, frequency_khz, mode)

    async def tune(self, frequency_khz: float, mode: str) -> None:
        await self.active.tune(frequency_khz, mode)

    async def select_band(self, band_id: str, frequency_khz: float = 0.0, mode: str = "") -> None:
        if self.active not in (self.owrx, self.own):
            raise ValueError("not an OpenWebRX receiver")
        await self.active.select_band(band_id, frequency_khz, mode)    # type: ignore[attr-defined]

    async def set_spectrum(self, enabled: bool) -> None:
        self.spectrum_enabled = enabled
        await self.active.set_spectrum(enabled)    # type: ignore[attr-defined]

    async def apply_usb_options(self) -> None:
        if self.own is not None:
            await self.own.apply_options()

    async def close(self) -> None:
        self._turn += 1
        await self.active.close()
