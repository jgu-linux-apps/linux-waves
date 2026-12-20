"""GSM 06.10 voice codec (WAV49 / "Microsoft GSM" framing) through ctypes, for FRN.

libgsm (package libgsm1, permissive TU Berlin licence) is already on Ubuntu. FRN sends one voice packet of
5 x 65 bytes = 325 bytes per 200 ms: each 65-byte block holds two 20 ms GSM frames (2 x 160 samples) at
8 kHz mono, 16-bit. In WAV49 mode libgsm writes the two frames of a block as 32 + 33 bytes and reads them
back as 33 + 32 bytes, so frames must always be handled in pairs and every stream needs its own state.

Also here: the small 48 kHz <-> 8 kHz converters between the app's audio (48 kHz) and FRN (8 kHz)."""
from __future__ import annotations

import array
import ctypes
import ctypes.util
import sys

RATE = 8000
FRAME_SAMPLES = 160                               # one GSM frame, 20 ms
BLOCK_SAMPLES = 2 * FRAME_SAMPLES                 # one WAV49 block (two frames), 40 ms
BLOCK_BYTES = 65
BLOCKS_PER_PACKET = 5
PACKET_SAMPLES = BLOCKS_PER_PACKET * BLOCK_SAMPLES   # 1600 samples = 200 ms
PACKET_BYTES = BLOCKS_PER_PACKET * BLOCK_BYTES       # 325
PACKET_PCM_BYTES = PACKET_SAMPLES * 2                # 3200
GSM_OPT_WAV49 = 4
RATIO = 6                                         # 48000 / 8000


class GsmError(RuntimeError):
    pass


_lib: ctypes.CDLL | None = None


def _load() -> ctypes.CDLL:
    global _lib
    if _lib is not None:
        return _lib
    name = ctypes.util.find_library("gsm") or "libgsm.so.1"
    try:
        lib = ctypes.CDLL(name)
    except OSError as exc:
        raise GsmError("libgsm not found (package libgsm1)") from exc
    lib.gsm_create.restype = ctypes.c_void_p
    lib.gsm_create.argtypes = []
    lib.gsm_destroy.argtypes = [ctypes.c_void_p]
    lib.gsm_option.restype = ctypes.c_int
    lib.gsm_option.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    lib.gsm_encode.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    lib.gsm_decode.restype = ctypes.c_int
    lib.gsm_decode.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    _lib = lib
    return lib


def available() -> bool:
    try:
        _load()
        return True
    except GsmError:
        return False


class _Gsm:
    def __init__(self) -> None:
        self._lib = _load()
        self._h = self._lib.gsm_create()
        if not self._h:
            raise GsmError("gsm_create failed")
        one = ctypes.c_int(1)
        if self._lib.gsm_option(self._h, GSM_OPT_WAV49, ctypes.byref(one)) == -1:
            self.close()
            raise GsmError("this libgsm has no WAV49 support")

    def close(self) -> None:
        if self._h:
            self._lib.gsm_destroy(self._h)
            self._h = None

    def __del__(self) -> None:
        self.close()


class GsmEncoder(_Gsm):
    def encode(self, pcm: bytes) -> bytes:
        """3200 bytes of 8 kHz S16 native-endian PCM (200 ms) -> one 325-byte FRN packet."""
        if len(pcm) != PACKET_PCM_BYTES:
            raise ValueError(f"need {PACKET_PCM_BYTES} bytes of PCM, got {len(pcm)}")
        src = (ctypes.c_int16 * PACKET_SAMPLES).from_buffer_copy(pcm)
        out = (ctypes.c_ubyte * PACKET_BYTES)()
        base_in, base_out = ctypes.addressof(src), ctypes.addressof(out)
        for b in range(BLOCKS_PER_PACKET):
            s = base_in + b * BLOCK_SAMPLES * 2
            d = base_out + b * BLOCK_BYTES
            self._lib.gsm_encode(self._h, s, d)                          # 32 bytes
            self._lib.gsm_encode(self._h, s + FRAME_SAMPLES * 2, d + 32)  # 33 bytes
        return bytes(out)


class GsmDecoder(_Gsm):
    def decode(self, packet: bytes) -> bytes:
        """One 325-byte FRN packet -> 3200 bytes of 8 kHz S16 native-endian PCM. Raises GsmError on bad data."""
        if len(packet) != PACKET_BYTES:
            raise ValueError(f"need {PACKET_BYTES} bytes, got {len(packet)}")
        src = (ctypes.c_ubyte * PACKET_BYTES).from_buffer_copy(packet)
        out = (ctypes.c_int16 * PACKET_SAMPLES)()
        base_in, base_out = ctypes.addressof(src), ctypes.addressof(out)
        bad = 0
        for b in range(BLOCKS_PER_PACKET):
            s = base_in + b * BLOCK_BYTES
            d = base_out + b * BLOCK_SAMPLES * 2
            bad += self._lib.gsm_decode(self._h, s, d) == -1                       # 33 bytes
            bad += self._lib.gsm_decode(self._h, s + 33, d + FRAME_SAMPLES * 2) == -1   # 32 bytes
        if bad:
            raise GsmError(f"{bad} GSM frame(s) could not be decoded")
        return bytes(out)


def _samples(pcm: bytes, little: bool) -> array.array:
    a = array.array("h")
    a.frombytes(pcm)
    if little != (sys.byteorder == "little"):
        a.byteswap()
    return a


def _bytes(a: array.array, little: bool) -> bytes:
    if little != (sys.byteorder == "little"):
        a = array.array("h", a)
        a.byteswap()
    return a.tobytes()


def downsample_48k(pcm: bytes) -> bytes:
    """48 kHz S16LE -> 8 kHz S16 native. Average of each 6 samples: a simple low-pass, enough for voice
    that the GSM codec cuts at about 3.4 kHz anyway."""
    a = _samples(pcm, little=True)
    n = len(a) // RATIO
    out = array.array("h", (sum(a[i * RATIO:(i + 1) * RATIO]) // RATIO for i in range(n)))
    return _bytes(out, little=(sys.byteorder == "little"))


class Upsampler:
    """8 kHz S16 native -> 48 kHz S16LE by linear interpolation, continuous across packets of one speaker."""

    def __init__(self) -> None:
        self._last = 0

    def process(self, pcm: bytes) -> bytes:
        a = _samples(pcm, little=(sys.byteorder == "little"))
        out = array.array("h")
        prev = self._last
        for s in a:
            d = s - prev
            out.extend(prev + d * k // RATIO for k in range(1, RATIO + 1))
            prev = s
        self._last = prev
        return _bytes(out, little=True)

    def reset(self) -> None:
        self._last = 0
