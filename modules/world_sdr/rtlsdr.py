"""The user's own USB receiver through librtlsdr (ctypes): dongles with the RTL2832U chip, the RTL-SDR family.

The library is optional. Ubuntu's package librtlsdr0 also brings the udev rules (group plugdev) and is built to take the
device away from the kernel's TV driver (dvb_usb_rtl28xxu) by itself and to give it back afterwards, so there is nothing
to blacklist. Read in the source of 2.0.3: the RTL-SDR Blog V4 is recognised by its USB texts and tunes below 28.8 MHz
like anywhere else.

Receiving only: this binding has no function that could transmit, and the chip cannot."""
from __future__ import annotations

import ctypes
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

SYSFS = Path("/sys/bus/usb/devices")
SONAMES = ("librtlsdr.so.0", "librtlsdr.so.2")
ERR_ACCESS, ERR_NO_DEVICE, ERR_BUSY = -3, -4, -6       # libusb.h
BUFFERS = 15
BUFFER_BYTES = 16384 * 12                              # 41 ms at 2.4 MS/s; USB wants a multiple of 512

# the reasons a caller can explain to the user
LIBRARY, NO_DEVICE, BUSY, PERMISSION, TUNER, LOST, FAILED = (
    "library", "no_device", "busy", "permission", "tuner", "lost", "failed")

TUNERS = {1: "E4000", 2: "FC0012", 3: "FC0013", 4: "FC2580", 5: "R820T/R860", 6: "R828D"}
RANGES = {1: (52e6, 2200e6), 2: (22e6, 948e6), 3: (22e6, 1100e6), 4: (146e6, 924e6)}
USUAL_RANGE = (24e6, 1766e6)
V4_LOW_HZ = 500e3                                      # Blog V4 and V4L: a converter for short wave inside

_IDS = {                                               # known_devices of librtlsdr
    "0bda": "2832 2838", "0413": "6680 6f0f", "0458": "707f", "0ccd": "00a9 00b3 00b4 00b5 00b7 00b8 00b9 00c0 00c6 00d3 "
    "00d7 00e0", "1554": "5020", "15f4": "0131 0133", "185b": "0620 0650 0680", "1b80": "d393 d394 d395 d397 d398 d39d "
    "d3a4 d3a8 d3af d3b0", "1d19": "1101 1102 1103 1104", "1f4d": "a803 b803 c803 d286 d803"}
KNOWN_IDS = frozenset((vid, pid) for vid, pids in _IDS.items() for pid in pids.split())


class RtlError(RuntimeError):
    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason


@dataclass(frozen=True)
class UsbDevice:
    manufacturer: str = ""
    product: str = ""
    serial: str = ""
    path: str = ""             # where it is plugged in ("3-2"), known only from plugged()

    @property
    def title(self) -> str:
        if self.manufacturer == "RTLSDRBlog":
            return f"RTL-SDR {self.product}".strip()
        maker = "" if self.manufacturer.casefold() in ("", "realtek", "generic") else self.manufacturer
        return " ".join(x for x in (maker, self.product) if x) or "RTL-SDR"

    @property
    def is_v4(self) -> bool:
        return self.manufacturer == "RTLSDRBlog" and self.product in ("Blog V4", "Blog V4L")


def plugged(root: Path = SYSFS) -> tuple[UsbDevice, ...]:
    """Receivers that are plugged in, as the kernel lists them. Opens nothing and needs no library."""
    def text(d: Path, name: str) -> str:
        try:
            return (d / name).read_text(encoding="utf-8", errors="replace").strip()[:80]
        except OSError:
            return ""
    try:
        dirs = sorted(root.iterdir())
    except OSError:
        return ()
    return tuple(UsbDevice(text(d, "manufacturer"), text(d, "product"), text(d, "serial"), d.name) for d in dirs
                 if ":" not in d.name and (text(d, "idVendor"), text(d, "idProduct")) in KNOWN_IDS)


READ_CB = ctypes.CFUNCTYPE(None, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_uint32, ctypes.c_void_p)
_lib = None


def _load():
    global _lib
    if _lib is not None:
        return _lib
    error: OSError | None = None
    for name in SONAMES:
        try:
            lib = ctypes.CDLL(name)
            break
        except OSError as exc:
            error = exc
    else:
        raise RtlError(LIBRARY, str(error)) from error
    dev, u32, integer = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int
    for name, result, args in (
            ("get_device_count", u32, []),
            ("get_device_usb_strings", integer, [u32, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p]),
            ("open", integer, [ctypes.POINTER(ctypes.c_void_p), u32]),
            ("close", integer, [dev]),
            ("set_center_freq", integer, [dev, u32]),
            ("set_freq_correction", integer, [dev, integer]),
            ("get_tuner_type", integer, [dev]),
            ("get_tuner_gains", integer, [dev, ctypes.POINTER(ctypes.c_int)]),
            ("set_tuner_gain", integer, [dev, integer]),
            ("set_tuner_gain_mode", integer, [dev, integer]),
            ("set_agc_mode", integer, [dev, integer]),
            ("set_sample_rate", integer, [dev, u32]),
            ("get_sample_rate", u32, [dev]),
            ("reset_buffer", integer, [dev]),
            ("read_async", integer, [dev, READ_CB, ctypes.c_void_p, u32, u32]),
            ("cancel_async", integer, [dev])):
        fn = getattr(lib, f"rtlsdr_{name}")
        fn.restype, fn.argtypes = result, args
    _lib = lib
    return lib


def available() -> bool:
    try:
        _load()
        return True
    except RtlError:
        return False


def list_devices(lib=None) -> list[UsbDevice]:
    """In the library's own order: the place in this list is the number to open."""
    lib = lib or _load()
    out = []
    for i in range(lib.rtlsdr_get_device_count()):
        texts = [ctypes.create_string_buffer(256) for _n in range(3)]
        lib.rtlsdr_get_device_usb_strings(i, *texts)             # fails without permission: the texts stay empty
        out.append(UsbDevice(*(t.value.decode("utf-8", "replace") for t in texts)))
    return out


class RtlDevice:
    """One open receiver. ``stream()`` blocks in its own thread; everything else may be called meanwhile."""

    def __init__(self, index: int = 0, lib=None) -> None:
        self._lib = lib = lib or _load()
        self._lock = threading.RLock()
        self._dev: ctypes.c_void_p | None = None
        self._stopping = False
        count = lib.rtlsdr_get_device_count()
        if not 0 <= index < count:
            raise RtlError(NO_DEVICE, f"number {index} of {count}")
        self.device = list_devices(lib)[index]
        handle = ctypes.c_void_p()
        r = lib.rtlsdr_open(ctypes.byref(handle), index)
        if r < 0:
            raise RtlError({ERR_ACCESS: PERMISSION, ERR_BUSY: BUSY, ERR_NO_DEVICE: NO_DEVICE}.get(r, FAILED), f"open: {r}")
        if not handle.value:                   # 0 but no device: the kernel driver could not be detached
            raise RtlError(BUSY, "the kernel driver keeps it")
        self._dev = handle
        self.tuner = lib.rtlsdr_get_tuner_type(handle)
        if self.tuner not in TUNERS:           # the library then "works", on a path that receives nothing useful
            self.close()
            raise RtlError(TUNER, str(self.tuner))
        n = max(0, lib.rtlsdr_get_tuner_gains(handle, None))
        gains = (ctypes.c_int * max(1, n))()
        if n:
            lib.rtlsdr_get_tuner_gains(handle, gains)
        self.gains = tuple(gains[:n])          # tenths of dB

    @property
    def range_hz(self) -> tuple[float, float]:
        lo, hi = RANGES.get(self.tuner, USUAL_RANGE)
        return (V4_LOW_HZ if self.device.is_v4 else lo), hi

    def _call(self, name: str, *args, fine: tuple[int, ...] = ()) -> int:
        with self._lock:
            if self._dev is None:
                raise RtlError(LOST, "closed")
            r = getattr(self._lib, f"rtlsdr_{name}")(self._dev, *args)
        if r < 0 and r not in fine:
            raise RtlError(LOST if r == ERR_NO_DEVICE else FAILED, f"{name}: {r}")
        return r

    def set_sample_rate(self, rate: int) -> None:
        self._call("set_sample_rate", int(rate))

    def set_center(self, hz: float) -> None:
        self._call("set_center_freq", int(round(hz)))

    def set_ppm(self, ppm: int) -> None:
        self._call("set_freq_correction", int(ppm), fine=(-2,))        # -2: it already is

    def set_gain(self, tenths: int | None) -> None:
        """None: the tuner's own automatic gain. Else the nearest step the tuner has."""
        self._call("set_agc_mode", 0)
        if tenths is None or not self.gains:
            self._call("set_tuner_gain_mode", 0)
            return
        self._call("set_tuner_gain_mode", 1)
        self._call("set_tuner_gain", min(self.gains, key=lambda g: abs(g - tenths)))

    def stream(self, on_data: Callable[[bytes], None]) -> None:
        """Hand over raw 8-bit I/Q until ``cancel()``. Raises LOST when the receiver goes away."""
        def received(buf, length, _ctx) -> None:
            if self._stopping:                 # cancel() may have come before the library had begun
                self._lib.rtlsdr_cancel_async(self._dev)
                return
            try:
                on_data(ctypes.string_at(buf, length))
            except Exception:                  # must not travel into C
                log.exception("USB receiver data handler failed")
        callback = READ_CB(received)           # kept alive by this frame
        self._call("reset_buffer")
        r = self._lib.rtlsdr_read_async(self._dev, callback, None, BUFFERS, BUFFER_BYTES)
        if not self._stopping:
            raise RtlError(LOST, f"read_async: {r}")

    def cancel(self) -> None:
        with self._lock:
            self._stopping = True
            if self._dev is not None:
                self._lib.rtlsdr_cancel_async(self._dev)

    def close(self) -> None:
        """Only after ``stream()`` has returned: the library frees what the stream uses."""
        with self._lock:
            dev, self._dev = self._dev, None
        if dev is not None:
            self._lib.rtlsdr_close(dev)
