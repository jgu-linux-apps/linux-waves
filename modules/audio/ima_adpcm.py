"""IMA ADPCM decoder as used by OpenWebRX for its audio and spectrum streams.

This follows OpenWebRX's own browser decoder (htdocs/lib/AudioEngine.js, ``ImaAdpcmCodec``) step for step,
including its quirks, because that is what the server's encoder is matched to:

* two 4-bit codes per byte, low nibble first;
* the step used for a code is the one computed for the *previous* code (``step`` is updated last);
* audio streams carry a sync block every ~1000 bytes: the ASCII word ``SYNC`` and then two little-endian
  int16 values, ``stepIndex`` and ``predictor``, which re-seed the decoder so a lost frame heals itself;
* spectrum rows are encoded without sync, each row on a fresh decoder, and start with ``FFT_PAD`` samples
  that are not part of the row; the remaining values are dB * 100.

Pure Python: an OpenWebRX audio stream is 12 000 samples/s (6 kB/s), well within what a loop can do."""
from __future__ import annotations

import array
import struct
import sys

INDEX_TABLE = (-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8)
STEP_TABLE = (
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45,
    50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307,
    337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066,
    2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442,
    11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767)
SYNC_WORD = b"SYNC"
SYNC_INTERVAL = 1000          # bytes of codes after one sync block (the browser decoder's counter)
FFT_PAD = 10                  # COMPRESS_FFT_PAD_N in openwebrx.js / csdr


class ImaAdpcmDecoder:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.step_index = 0
        self.predictor = 0
        self.step = 0
        self._phase = 0          # 0: looking for SYNC, 1: reading the 4 state bytes, 2: decoding
        self._matched = 0
        self._state = bytearray()
        self._counter = 0

    def _nibble(self, code: int) -> int:
        self.step_index = min(88, max(0, self.step_index + INDEX_TABLE[code]))
        step = self.step
        diff = step >> 3
        if code & 1:
            diff += step >> 2
        if code & 2:
            diff += step >> 1
        if code & 4:
            diff += step
        if code & 8:
            diff = -diff
        self.predictor = min(32767, max(-32768, self.predictor + diff))
        self.step = STEP_TABLE[self.step_index]
        return self.predictor

    def decode(self, data: bytes) -> list[int]:
        """Codes only (no sync blocks): spectrum rows."""
        out: list[int] = []
        nib = self._nibble
        for b in data:
            out.append(nib(b & 0x0F))
            out.append(nib(b >> 4))
        return out

    def decode_with_sync(self, data: bytes) -> list[int]:
        """Audio stream with SYNC blocks. Bytes before the first sync are skipped, like the browser does."""
        out: list[int] = []
        nib = self._nibble
        for b in data:
            if self._phase == 0:
                if b == SYNC_WORD[self._matched]:
                    self._matched += 1
                    if self._matched == 4:
                        self._state.clear()
                        self._phase = 1
                else:
                    self._matched = 1 if b == SYNC_WORD[0] else 0
            elif self._phase == 1:
                self._state.append(b)
                if len(self._state) == 4:
                    self.step_index, self.predictor = struct.unpack("<hh", bytes(self._state))
                    self.step_index = min(88, max(0, self.step_index))
                    self._counter = SYNC_INTERVAL
                    self._phase = 2
            else:
                out.append(nib(b & 0x0F))
                out.append(nib(b >> 4))
                if self._counter == 0:
                    self._matched = 0
                    self._phase = 0
                else:
                    self._counter -= 1
        return out


def pcm_s16le(samples: list[int]) -> bytes:
    a = array.array("h", samples)
    if sys.byteorder != "little":
        a.byteswap()
    return a.tobytes()


def decode_fft_row(data: bytes) -> list[float]:
    """One compressed OpenWebRX spectrum row -> dB values (low to high frequency)."""
    values = ImaAdpcmDecoder().decode(data)
    return [v / 100.0 for v in values[FFT_PAD:]]


# ---------------------------------------------------------------- encoder (tests and the fake server only)
class ImaAdpcmEncoder:
    """Mirror of the decoder: encodes so that ImaAdpcmDecoder reproduces the signal approximately."""

    def __init__(self) -> None:
        self.step_index = 0
        self.predictor = 0
        self.step = 0

    def _code(self, sample: int) -> int:
        step = self.step
        diff = sample - self.predictor
        code = 0
        if diff < 0:
            code, diff = 8, -diff
        if step:
            if diff >= step:
                code |= 4
                diff -= step
            if diff >= step >> 1:
                code |= 2
                diff -= step >> 1
            if diff >= step >> 2:
                code |= 1
        # run the decoder's update so both sides stay in step
        self.step_index = min(88, max(0, self.step_index + INDEX_TABLE[code]))
        d = step >> 3
        if code & 1:
            d += step >> 2
        if code & 2:
            d += step >> 1
        if code & 4:
            d += step
        if code & 8:
            d = -d
        self.predictor = min(32767, max(-32768, self.predictor + d))
        self.step = STEP_TABLE[self.step_index]
        return code

    def encode(self, samples: list[int]) -> bytes:
        if len(samples) % 2:
            samples = list(samples) + [samples[-1] if samples else 0]
        out = bytearray()
        for i in range(0, len(samples), 2):
            out.append(self._code(samples[i]) | (self._code(samples[i + 1]) << 4))
        return bytes(out)

    def encode_with_sync(self, samples: list[int]) -> bytes:
        """Audio framing: SYNC + state, then SYNC_INTERVAL + 1 bytes of codes, repeated."""
        out = bytearray()
        per_block = (SYNC_INTERVAL + 1) * 2
        for i in range(0, len(samples), per_block):
            out += SYNC_WORD + struct.pack("<hh", self.step_index, self.predictor)
            out += self.encode(samples[i:i + per_block])
        return bytes(out)
