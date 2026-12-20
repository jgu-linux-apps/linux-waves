"""Opus voice codec through ctypes (libopus0, already part of every Ubuntu desktop).

Mumble sends one Opus packet per 10-60 ms frame; packets from different speakers need their own decoder,
which is why this talks to libopus directly instead of building one GStreamer pipeline per speaker.
Fixed format here: 48 kHz, mono, signed 16-bit little-endian PCM."""
from __future__ import annotations

import ctypes
import ctypes.util

RATE = 48000
FRAME_MS = 20
FRAME_SAMPLES = RATE * FRAME_MS // 1000          # 960
FRAME_BYTES = FRAME_SAMPLES * 2
MAX_FRAME_SAMPLES = RATE * 120 // 1000           # largest Opus frame (120 ms)

OPUS_APPLICATION_VOIP = 2048
OPUS_SET_BITRATE_REQUEST = 4002
OPUS_SET_INBAND_FEC_REQUEST = 4012
OPUS_SET_PACKET_LOSS_PERC_REQUEST = 4014
OPUS_OK = 0


class OpusError(RuntimeError):
    pass


_lib: ctypes.CDLL | None = None


def _load() -> ctypes.CDLL:
    global _lib
    if _lib is not None:
        return _lib
    name = ctypes.util.find_library("opus") or "libopus.so.0"
    try:
        lib = ctypes.CDLL(name)
    except OSError as exc:
        raise OpusError("libopus not found (package libopus0)") from exc
    lib.opus_encoder_create.restype = ctypes.c_void_p
    lib.opus_encoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    lib.opus_encode.restype = ctypes.c_int32
    lib.opus_encode.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int32]
    lib.opus_encoder_destroy.argtypes = [ctypes.c_void_p]
    lib.opus_encoder_ctl.restype = ctypes.c_int
    lib.opus_encoder_ctl.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int32]   # setters take one int
    lib.opus_decoder_create.restype = ctypes.c_void_p
    lib.opus_decoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    lib.opus_decode.restype = ctypes.c_int
    lib.opus_decode.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int32, ctypes.c_char_p, ctypes.c_int,
                                ctypes.c_int]
    lib.opus_decoder_destroy.argtypes = [ctypes.c_void_p]
    lib.opus_strerror.restype = ctypes.c_char_p
    lib.opus_strerror.argtypes = [ctypes.c_int]
    _lib = lib
    return lib


def available() -> bool:
    try:
        _load()
        return True
    except OpusError:
        return False


def _err(lib: ctypes.CDLL, code: int) -> str:
    return (lib.opus_strerror(code) or b"?").decode("ascii", "replace")


class OpusEncoder:
    def __init__(self, bitrate: int = 40000) -> None:
        self._lib = _load()
        err = ctypes.c_int(0)
        self._st = self._lib.opus_encoder_create(RATE, 1, OPUS_APPLICATION_VOIP, ctypes.byref(err))
        if err.value != OPUS_OK or not self._st:
            raise OpusError(f"encoder: {_err(self._lib, err.value)}")
        self._lib.opus_encoder_ctl(self._st, OPUS_SET_BITRATE_REQUEST, int(bitrate))
        self._lib.opus_encoder_ctl(self._st, OPUS_SET_INBAND_FEC_REQUEST, 1)
        self._lib.opus_encoder_ctl(self._st, OPUS_SET_PACKET_LOSS_PERC_REQUEST, 5)
        self._out = ctypes.create_string_buffer(4000)

    def encode(self, pcm: bytes) -> bytes:
        """One 20 ms frame (1920 bytes) -> one Opus packet."""
        if len(pcm) != FRAME_BYTES:
            raise ValueError(f"expected {FRAME_BYTES} bytes, got {len(pcm)}")
        if not self._st:
            raise OpusError("encoder closed")
        n = self._lib.opus_encode(self._st, pcm, FRAME_SAMPLES, self._out, len(self._out))
        if n < 0:
            raise OpusError(f"encode: {_err(self._lib, n)}")
        return self._out.raw[:n]

    def close(self) -> None:
        if self._st:
            self._lib.opus_encoder_destroy(self._st)
            self._st = None

    def __del__(self) -> None:
        self.close()


class OpusDecoder:
    def __init__(self) -> None:
        self._lib = _load()
        err = ctypes.c_int(0)
        self._st = self._lib.opus_decoder_create(RATE, 1, ctypes.byref(err))
        if err.value != OPUS_OK or not self._st:
            raise OpusError(f"decoder: {_err(self._lib, err.value)}")
        self._out = ctypes.create_string_buffer(MAX_FRAME_SAMPLES * 2)

    def decode(self, packet: bytes | None) -> bytes:
        """Opus packet -> PCM. None asks libopus to conceal one lost 20 ms frame."""
        if not self._st:
            raise OpusError("decoder closed")
        if packet:
            n = self._lib.opus_decode(self._st, packet, len(packet), self._out, MAX_FRAME_SAMPLES, 0)
        else:
            n = self._lib.opus_decode(self._st, None, 0, self._out, FRAME_SAMPLES, 0)
        if n < 0:
            raise OpusError(f"decode: {_err(self._lib, n)}")
        return self._out.raw[:n * 2]

    def close(self) -> None:
        if self._st:
            self._lib.opus_decoder_destroy(self._st)
            self._st = None

    def __del__(self) -> None:
        self.close()
