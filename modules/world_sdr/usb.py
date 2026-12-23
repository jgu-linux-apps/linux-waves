"""The user's own USB receiver as a ReceiverBackend: address ``usb://0``, kind ``usb``.

Nothing goes over the network. The user is its only listener, so its tuner may move without asking: a frequency inside
the 2 MHz window it hears at once is picked by the software, any other one moves the window.

Threads: one blocks in librtlsdr and queues raw samples, one computes (dsp.py), and the results go to the asyncio loop,
which alone changes the state and writes to the sound output, as the web receivers' adapters do."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import queue
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from core.contracts import AudioSink, ReceiverBackend
from core.i18n import _
from core.models import PublicReceiver, ReceiverBand, ReceiverInfo, ReceiverState, ReceiverStatus, SpectrumFrame

from . import rtlsdr
from .listen import distance_km
from .rtlsdr import RtlError

log = logging.getLogger(__name__)

SCHEME = "usb://"
MODES = ("AM", "AMN", "USB", "LSB", "CW", "FM", "WFM")
HALF_WINDOW_HZ = 1e6           # dsp.WINDOW_HZ / 2; dsp (NumPy) is loaded only when the receiver is used
EDGE_HZ = 10e3
RASTER_HZ = 25e3
QUEUE_BLOCKS = 12              # half a second; then the oldest work is late anyway
STALE_BLOCKS = 2               # pieces that were on their way while the tuner moved
SILENCE_S = 5.0                # no samples for this long: the receiver hangs
ANTENNA_KM = 40.0              # "near": the antenna hears the surroundings of the place it stands in
INSTALL = "sudo /usr/bin/apt install librtlsdr0"


@dataclass(frozen=True)
class UsbOptions:
    gain: int | None = None            # tenths of dB, None: automatic
    ppm: int = 0
    place: str = ""                    # where the antenna stands
    lat: float | None = None
    lon: float | None = None


def is_usb(address: str) -> bool:
    return address.strip().casefold().startswith(SCHEME)


def device_index(address: str) -> int:
    m = re.fullmatch(r"usb://(\d{1,2})/?", address.strip().casefold())
    if m is None:
        raise ValueError(_("Not a valid receiver address: {text}").format(text=address.strip()[:80]))
    return int(m[1])


def usb_address(index: int) -> str:
    return f"{SCHEME}{index}"


def explain(reason: str) -> str:
    """Why the receiver cannot be used, and what helps."""
    return {
        rtlsdr.LIBRARY: _("The driver library of the USB receiver is missing. Install it in a terminal: {command}. Then "
                          "unplug the receiver and plug it in again.").format(command=INSTALL),
        rtlsdr.NO_DEVICE: _("The USB receiver is not plugged in."),
        rtlsdr.BUSY: _("Another program is using the USB receiver. Close it and try again."),
        rtlsdr.PERMISSION: _("The system does not let you use the USB receiver. Unplug it and plug it in again. If that does "
                             "not help, your account must belong to the group plugdev."),
        rtlsdr.TUNER: _("The USB receiver answers, but its tuner is not recognised. Unplug it and plug it in again."),
        rtlsdr.LOST: _("The USB receiver was unplugged or stopped answering. Plug it in again and press Listen."),
    }.get(reason, _("The USB receiver could not be started. Unplug it, plug it in again and try once more."))


def antenna_receiver(index: int, options: UsbOptions, home: tuple[float, float] | None) -> PublicReceiver | None:
    """The user's antenna as an entry like those of the public lists, or None where it cannot help: it hears the place
    it stands in, not a city chosen elsewhere in the world."""
    if home is None or options.lat is None or options.lon is None \
            or distance_km(*home, options.lat, options.lon) > ANTENNA_KM:
        return None
    return PublicReceiver(usb_address(index), receiver_info(options))


def receiver_info(options: UsbOptions, span: tuple[float, float] = rtlsdr.USUAL_RANGE, model: str = "") -> ReceiverInfo:
    name = _("My antenna")
    return ReceiverInfo(name=name, location=options.place, users=1, min_hz=span[0], max_hz=span[1], lat=options.lat,
                        lon=options.lon, antenna=model, kind="usb", bands=(ReceiverBand("usb", name, *span),))


def window_center(hz: float) -> float:
    """Middle of a window with ``hz`` inside. Off every channel raster, because the middle of such a receiver can hold a
    false signal, and 100 kHz to the side, so that the wanted channel is not next to it."""
    return round((hz + 100e3) / RASTER_HZ) * RASTER_HZ + RASTER_HZ / 2


class UsbReceiver(ReceiverBackend):
    kind = "usb"
    modes = MODES

    def __init__(self, on_state: Callable[[ReceiverState], None], sink: AudioSink,
                 options: Callable[[], UsbOptions] = UsbOptions, *,
                 on_spectrum: Callable[[SpectrumFrame | None, str], None] | None = None,
                 open_device: Callable[[int], Any] = rtlsdr.RtlDevice, silence_s: float = SILENCE_S) -> None:
        self._on_state, self._sink, self._options = on_state, sink, options
        self._on_spectrum = on_spectrum
        self.spectrum_enabled = on_spectrum is not None
        self._open_device = open_device
        self._silence_s = silence_s
        self._lock: asyncio.Lock | None = None         # one at a time talks to the device: open, move the tuner, close
        self._gen = 0
        self._tune_no = 0
        self._dev: Any = None
        self._pipe: Any = None
        self._queue: queue.Queue | None = None
        self._threads: list[threading.Thread] = []
        self._watch: asyncio.Task | None = None
        self._failing: asyncio.Task | None = None
        self._center = 0.0
        self._sink_rate = 0
        self._last_block = 0.0
        self._last_level_pub = 0.0
        self._rows = 0
        self.dropped = 0                               # pieces lost because the computer was too slow
        self.gains: tuple[int, ...] = ()
        self.state = ReceiverState()

    # ---------------------------------------------------------------- state
    def _set(self, **changes: Any) -> None:
        self.state = replace(self.state, **changes)
        try:
            self._on_state(self.state)
        except Exception:
            log.exception("receiver state callback failed")

    def _publish_spectrum(self, frame: SpectrumFrame | None, message: str = "") -> None:
        if self._on_spectrum is not None:
            try:
                self._on_spectrum(frame, message)
            except Exception:
                log.exception("spectrum callback failed")

    def _busy(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def _window(self, center: float) -> dict[str, Any]:
        self._center = center
        return {"band_id": f"usb:{center:.0f}", "band_lo_hz": center - HALF_WINDOW_HZ, "band_hi_hz": center + HALF_WINDOW_HZ}

    # ---------------------------------------------------------------- contract
    async def probe(self, address: str) -> ReceiverInfo:
        device_index(address)
        return receiver_info(self._options())

    async def open(self, address: str, frequency_khz: float, mode: str) -> None:
        await self.close()
        self._gen += 1
        gen = self._gen
        mode = mode if mode in MODES else "FM"
        options = self._options()
        self._set(status=ReceiverStatus.CONNECTING, address=address.strip(), message=_("Starting your USB receiver…"),
                  frequency_khz=frequency_khz, mode=mode, rssi_dbm=None, rssi_db=None, info=receiver_info(options),
                  sample_rate=0.0, band_id="", band_name="", band_lo_hz=0.0, band_hi_hz=0.0, bookmarks=(), band_refused=False)
        async with self._busy():
            if gen != self._gen:
                return
            dev, hz = None, frequency_khz * 1000
            try:
                index = device_index(address)
                from . import dsp
                dev = await asyncio.to_thread(self._open_device, index)
                lo, hi = dev.range_hz
                if gen == self._gen:
                    if not lo <= hz <= hi:
                        raise ValueError(self._out_of_range(hz, lo, hi))
                    center = window_center(hz)
                    await asyncio.to_thread(self._prepare, dev, options, dsp.RATE, center)
            except (RtlError, ValueError, ImportError) as exc:
                log.warning("USB receiver: %s", exc)
                if dev is not None:
                    await asyncio.to_thread(dev.close)
                if gen == self._gen:
                    self._set(status=ReceiverStatus.ERROR, message=explain(exc.reason) if isinstance(exc, RtlError) else
                              _("The Python library NumPy is missing (package python3-numpy).")
                              if isinstance(exc, ImportError) else str(exc))
                return
            if gen != self._gen:                       # Stop, or another receiver, while it was starting
                await asyncio.to_thread(dev.close)
                return
            log.info("USB receiver %s, tuner %s, %.4f MHz %s", dev.device.title, rtlsdr.TUNERS.get(dev.tuner), hz / 1e6, mode)
            self._dev, self.gains, self.dropped, self._rows = dev, dev.gains, 0, 0
            self._pipe = dsp.Pipeline(center, hz, mode)
            self._pipe.want_spectrum = self.spectrum_enabled
            self._queue = queue.Queue(QUEUE_BLOCKS)
            self._last_block = time.monotonic()
            self._set(info=receiver_info(options, (lo, hi), dev.device.title), **self._window(center))
            loop = asyncio.get_running_loop()
            self._threads = [
                threading.Thread(target=self._read, args=(gen, loop, dev, self._queue), name="usb-read", daemon=True),
                threading.Thread(target=self._compute, args=(gen, loop, self._pipe, self._queue), name="usb-dsp", daemon=True)]
            for t in self._threads:
                t.start()
            self._watch = asyncio.create_task(self._watchdog(gen), name="usb-watchdog")

    async def tune(self, frequency_khz: float, mode: str) -> None:
        if mode not in MODES:
            raise ValueError(_("Unsupported mode {mode}").format(mode=mode))
        hz, info = frequency_khz * 1000, self.state.info
        if self._dev is not None and info is not None and not info.min_hz <= hz <= info.max_hz:
            raise ValueError(self._out_of_range(hz, info.min_hz, info.max_hz))
        self._tune_no += 1
        number, gen = self._tune_no, self._gen
        self._reset_level()
        self._set(frequency_khz=frequency_khz, mode=mode)
        async with self._busy():
            if number != self._tune_no or gen != self._gen or self._dev is None:
                return                                 # a newer turn of the dial, or closed meanwhile
            if abs(hz - self._center) <= HALF_WINDOW_HZ - EDGE_HZ:
                self._pipe.tune(self._center, hz, mode)
                return
            center = window_center(hz)
            try:
                await asyncio.to_thread(self._dev.set_center, center)
            except RtlError as exc:
                self._fail(gen, explain(exc.reason))
                return
            self._drain()
            self._pipe.tune(center, hz, mode, STALE_BLOCKS)
            if gen == self._gen:
                self._set(**self._window(center))

    async def select_band(self, _band_id: str, frequency_khz: float = 0.0, mode: str = "") -> None:
        """Same call as for a web receiver; here every band is one tune away and nobody else listens."""
        await self.tune(frequency_khz or self.state.frequency_khz, mode or self.state.mode)

    async def set_spectrum(self, enabled: bool) -> None:
        self.spectrum_enabled = enabled and self._on_spectrum is not None
        if self._pipe is not None:
            self._pipe.want_spectrum = self.spectrum_enabled
        if not self.spectrum_enabled:
            self._publish_spectrum(None, _("Analyser switched off"))

    async def apply_options(self) -> None:
        """Gain, correction or the antenna's place changed in Settings while it plays."""
        gen, options = self._gen, self._options()
        async with self._busy():
            if gen != self._gen or self._dev is None:
                return
            try:
                await asyncio.to_thread(self._adjust, self._dev, options)
            except RtlError as exc:
                self._fail(gen, explain(exc.reason))
                return
            self._reset_level()
            info = self.state.info
            if info is not None and gen == self._gen:
                self._set(info=replace(info, location=options.place, lat=options.lat, lon=options.lon))

    async def close(self) -> None:
        self._gen += 1
        gen = self._gen
        async with self._busy():
            watch, self._watch = self._watch, None
            if watch is not None and watch is not asyncio.current_task():
                watch.cancel()
            dev, self._dev, self._pipe = self._dev, None, None
            threads, self._threads = self._threads, []
            if dev is not None:
                await asyncio.to_thread(self._shut, dev, threads)
            if self._sink_rate:
                self._sink_rate = 0
                with contextlib.suppress(Exception):
                    self._sink.stop()
            if self._rows:
                self._rows = 0
                self._publish_spectrum(None, "")
            if gen == self._gen and self.state.status not in (ReceiverStatus.DISCONNECTED, ReceiverStatus.ERROR):
                self._set(status=ReceiverStatus.DISCONNECTED, message=_("Disconnected"), rssi_db=None)

    # ---------------------------------------------------------------- the device (never on the loop's thread)
    @staticmethod
    def _adjust(dev: Any, options: UsbOptions) -> None:
        dev.set_ppm(options.ppm)
        dev.set_gain(options.gain)

    def _prepare(self, dev: Any, options: UsbOptions, rate: int, center: float) -> None:
        dev.set_sample_rate(rate)
        self._adjust(dev, options)
        dev.set_center(center)

    def _shut(self, dev: Any, threads: list[threading.Thread]) -> None:
        dev.cancel()
        for t in threads:
            t.join(3.0)
        if threads and threads[0].is_alive():          # closing now would free memory the library still uses
            log.error("The USB receiver does not stop; it stays open until the app ends")
            return
        dev.close()

    def _read(self, gen: int, loop: asyncio.AbstractEventLoop, dev: Any, q: queue.Queue) -> None:
        def put(raw: bytes) -> None:
            try:
                q.put_nowait(raw)
            except queue.Full:
                self.dropped += 1
                if self.dropped in (1, 10, 100) or self.dropped % 1000 == 0:
                    log.warning("USB receiver: the computer is too slow, %d pieces lost", self.dropped)
        message = ""
        try:
            dev.stream(put)
        except RtlError as exc:
            log.warning("USB receiver stream ended: %s", exc)
            message = explain(rtlsdr.LOST)
        except Exception:
            log.exception("USB receiver stream failed")
            message = explain(rtlsdr.FAILED)
        with contextlib.suppress(queue.Full):
            q.put(None, timeout=2.0)
        if message:
            self._post(loop, self._fail, gen, message)

    def _compute(self, gen: int, loop: asyncio.AbstractEventLoop, pipe: Any, q: queue.Queue) -> None:
        while (raw := q.get()) is not None:
            try:
                block = pipe.feed(raw)
            except Exception:
                log.exception("USB receiver signal processing failed")
                self._post(loop, self._fail, gen, explain(rtlsdr.FAILED))
                return
            self._post(loop, self._on_block, gen, block)

    @staticmethod
    def _post(loop: asyncio.AbstractEventLoop, fn: Callable, *args: Any) -> None:
        with contextlib.suppress(RuntimeError):        # the loop has ended: the app is closing
            loop.call_soon_threadsafe(fn, *args)

    def _drain(self) -> None:
        with contextlib.suppress(queue.Empty):
            while self._queue is not None:
                if self._queue.get_nowait() is None:   # the end of the stream is not old news
                    self._queue.put_nowait(None)
                    return

    # ---------------------------------------------------------------- on the loop
    @staticmethod
    def _out_of_range(hz: float, lo: float, hi: float) -> str:
        return _("Your USB receiver cannot tune to {mhz:.3f} MHz. It covers {lo:.1f}–{hi:.0f} MHz.").format(
            mhz=hz / 1e6, lo=lo / 1e6, hi=hi / 1e6)

    def _reset_level(self) -> None:
        if (reset := getattr(self._sink, "reset_level", None)) is not None:
            reset()

    def _on_block(self, gen: int, block: Any) -> None:
        if gen != self._gen:
            return
        self._last_block = now = time.monotonic()
        if block is None or block.marker_hz != self.state.frequency_khz * 1000:
            return                                     # received before the last turn of the dial
        if self._sink_rate != block.rate:
            try:
                if self._sink_rate:
                    self._sink.stop()
                self._sink.start(block.rate, "S16LE")
            except Exception as exc:
                self._fail(gen, _("Audio output failed: {reason}").format(reason=str(exc)[:140]))
                return
            self._sink_rate = block.rate
            self._set(sample_rate=float(block.rate))
        if self.state.status is not ReceiverStatus.CONNECTED:
            self._set(status=ReceiverStatus.CONNECTED, message=_("Receiving from your own antenna"))
        if block.level is not None:
            if (observe := getattr(self._sink, "observe", None)) is not None:
                observe(block.level)                   # first: it decides how loud this piece plays
            if now - self._last_level_pub >= 0.2:
                self._last_level_pub = now
                self._set(rssi_db=block.level)
        if block.pcm:
            try:
                self._sink.write(block.pcm)
            except Exception:
                log.exception("audio sink write failed")
        if block.bins and self.spectrum_enabled:
            from .dsp import spectrum_span
            lo, hi = spectrum_span(block.center_hz)
            self._rows += 1
            self._publish_spectrum(SpectrumFrame(start_hz=lo, stop_hz=hi, bins=block.bins, marker_hz=block.marker_hz,
                                                 synthetic=False, peak_db=max(block.bins)))

    def _fail(self, gen: int, message: str) -> None:
        if gen != self._gen:
            return
        self._gen += 1                                 # nothing from this session counts any more
        self._set(status=ReceiverStatus.ERROR, message=message, rssi_db=None)
        self._failing = asyncio.get_running_loop().create_task(self._after_failure(self._gen))

    async def _after_failure(self, gen: int) -> None:
        if gen == self._gen:                           # else a newer open() or close() has tidied up already
            await self.close()

    async def _watchdog(self, gen: int) -> None:
        while gen == self._gen:
            await asyncio.sleep(self._silence_s / 5)
            if gen == self._gen and time.monotonic() - self._last_block > self._silence_s:
                log.warning("USB receiver: no samples for %.0f s", self._silence_s)
                self._fail(gen, explain(rtlsdr.LOST))
