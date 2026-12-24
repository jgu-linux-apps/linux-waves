"""Quieter hiss between calls on a web receiver (v0.0.9-2, gentler since v0.0.14).

On FM (ports, railway) an empty channel is loud hiss, and OpenWebRX's audio levelling makes it as loud as speech
or louder. What gives the hiss away is the sound itself: it is perfectly even, while a station that transmits,
even a weak one, makes the loudness move with every syllable (a recording of the SP2SDK railway band: hiss
varied 0.07-0.20, a transmission 0.30-0.93, measured as below). A signal level clearly above the noise floor
also means a station. ``NoiseHush`` decides from both; ``HushSink`` wraps the playback sink and turns the hiss
down with short ramps, so it never clicks.

Only the user's own playback changes: nothing is sent to the receiver, nobody else hears a difference.
Music on broadcast stations can be even too, so this works only on FM channels and the AM airband."""
from __future__ import annotations

import array
import logging
import math
import sys
import threading
import time
from collections import deque
from collections.abc import Callable

from core.contracts import AudioSink

log = logging.getLogger(__name__)

QUIET_GAIN = 0.18      # hiss is turned down to this (-15 dB, about a third as loud): a voice taken for hiss is still heard
BLOCK_S = 0.01         # loudness is taken every 10 ms…
WINDOW_BLOCKS = 25     # …and its spread over the last 250 ms tells hiss from a transmission
EVEN = 0.21            # spread (std / mean) below this is hiss (usually 0.10, own USB receiver 0.14, rarely 0.20); a weak
                       # FM voice under hiss moves between 0.14 and 0.27
HANG_S = 1.0           # stays loud this long after the last sign of a station: pauses between words are not cut
MARGIN_DB = 6.0        # a signal level this far above the noise floor is a station, at once
LEVELS_S = 60.0        # the noise floor is a low percentile of the last minute of levels…
WARMUP_S = 2.0         # …known after this long
PERCENTILE = 0.10
ATTACK_S = 0.03        # quiet -> loud
RELEASE_S = 0.4        # loud -> quiet
REPORT_S = 20.0        # how often the log says what was heard


class NoiseHush:
    """Hiss or a station, from the audio (and the receiver's signal level when there is one)."""

    def __init__(self) -> None:
        self.levels: deque[tuple[float, float]] = deque()
        self.floor: float | None = None
        self._floor_at = 0.0
        self._first = 0.0
        self._level_until = 0.0          # wall clock: a strong signal level was seen
        self.blocks: deque[float] = deque(maxlen=WINDOW_BLOCKS)
        self._acc = 0.0                  # the 10 ms block being summed
        self._acc_n = 0
        self._loud_left = 0.0            # seconds of audio still played loud after the last uneven block
        self.spread = 0.0

    def reset(self) -> None:
        """Another frequency or band: its noise is not the same."""
        self.levels.clear()
        self.floor = None
        self._level_until = 0.0
        self.blocks.clear()
        self._acc, self._acc_n, self._loud_left, self.spread = 0.0, 0, 0.0, 0.0

    # ---------------------------------------------------------------- the receiver's signal level
    def observe(self, db: float, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        if not self.levels:
            self._first = now
        self.levels.append((now, db))
        while self.levels and self.levels[0][0] < now - LEVELS_S:
            self.levels.popleft()
        if now - self._first >= WARMUP_S and (self.floor is None or now - self._floor_at >= 0.5):
            ordered = sorted(v for _t, v in self.levels)
            self.floor, self._floor_at = ordered[int(len(ordered) * PERCENTILE)], now
        if self.floor is not None and db >= self.floor + MARGIN_DB:
            self._level_until = now + HANG_S

    # ---------------------------------------------------------------- the audio
    def listen(self, samples: array.array, rate: int) -> None:
        """Feed the audio about to be played; afterwards ``target()`` says how loud to play it."""
        size = max(1, int(rate * BLOCK_S))
        acc, n = self._acc, self._acc_n
        uneven = False
        for v in samples:
            acc += v if v >= 0 else -v
            n += 1
            if n == size:
                self.blocks.append(acc / size)
                acc, n = 0.0, 0
                if len(self.blocks) == WINDOW_BLOCKS:
                    mean = sum(self.blocks) / WINDOW_BLOCKS
                    if mean > 0:
                        sd = math.sqrt(sum((b - mean) ** 2 for b in self.blocks) / WINDOW_BLOCKS)
                        self.spread = sd / mean
                        if self.spread >= EVEN:
                            uneven = True
        self._acc, self._acc_n = acc, n
        duration = len(samples) / rate
        self._loud_left = HANG_S if uneven else max(0.0, self._loud_left - duration)

    def target(self, now: float | None = None) -> float:
        """1.0 while a station is heard (or nothing is known yet), QUIET_GAIN for hiss."""
        now = time.monotonic() if now is None else now
        if now < self._level_until or self._loud_left > 0 or len(self.blocks) < WINDOW_BLOCKS:
            return 1.0
        return QUIET_GAIN


class HushSink(AudioSink):
    """The receiver's playback, with the hiss turned down when ``enabled`` and ``applies()`` (FM, airband)."""

    def __init__(self, sink: AudioSink, enabled: bool = True, applies: Callable[[], bool] | None = None) -> None:
        self.sink = sink
        self.enabled = enabled
        self.applies = applies or (lambda: True)
        self.hush = NoiseHush()
        self._lock = threading.Lock()
        self._rate = 0
        self._swap = False
        self._gain = 1.0
        self._stats = [0.0, 0.0, 0, 0]          # input energy loud / quiet, samples loud / quiet
        self._spreads: list[float] = []
        self._report_at: float | None = None

    def __getattr__(self, name: str):            # level callbacks, playing, bytes_written… of the real sink
        return getattr(self.sink, name)

    def start(self, rate: int, fmt: str = "S16BE") -> None:
        with self._lock:
            self._rate = int(rate)
            self._swap = (fmt == "S16BE") != (sys.byteorder == "big")
            self._gain = 1.0
            self.hush.reset()
        self.sink.start(rate, fmt)

    def stop(self) -> None:
        with self._lock:
            self.hush.reset()
            self._gain = 1.0
        self.sink.stop()

    def set_volume(self, volume: float) -> None:
        self.sink.set_volume(volume)

    def observe(self, db: float) -> None:
        with self._lock:
            self.hush.observe(db)

    def reset_level(self) -> None:
        with self._lock:
            self.hush.reset()

    @property
    def gain(self) -> float:
        return self._gain

    def write(self, pcm: bytes) -> None:
        self.sink.write(self.process(pcm))

    def process(self, pcm: bytes, now: float | None = None) -> bytes:
        n = len(pcm) // 2
        if n == 0:
            return pcm
        try:
            active = self.enabled and self.applies()
        except Exception:
            active = False
        with self._lock:
            if not self._rate:
                return pcm
            if not active:
                if self._gain == 1.0:
                    return pcm
                target = 1.0
                samples = None
            else:
                samples = self._samples(pcm, n, self._swap)
                self.hush.listen(samples, self._rate)
                target = self.hush.target(now)
                self._measure(samples, n, target < 1.0, now)
            g0 = self._gain
            if g0 == 1.0 and target == 1.0:
                return pcm
            per = 1.0 / ((ATTACK_S if target > g0 else RELEASE_S) * self._rate)   # gain change per sample
            ramp = min(n, int(abs(target - g0) / per))         # samples until the target is reached
            g1 = target if ramp < n else g0 + (per * n if target > g0 else -per * n)
            self._gain = g1
            swap = self._swap
        if samples is None:
            samples = self._samples(pcm, n, swap)
        if g0 == g1:
            out = array.array("h", (int(s * g0) for s in samples))
        else:
            d = per if g1 > g0 else -per
            out = array.array("h", (int(s * (g0 + d * i if i < ramp else g1)) for i, s in enumerate(samples)))
        if swap:
            out.byteswap()
        return out.tobytes()

    @staticmethod
    def _samples(pcm: bytes, n: int, swap: bool) -> array.array:
        samples = array.array("h")
        samples.frombytes(pcm[: n * 2])
        if swap:
            samples.byteswap()
        return samples

    def _measure(self, samples: array.array, n: int, hiss: bool, now: float | None) -> None:
        """Every REPORT_S the log tells how even the sound was and what was done (caller holds the lock)."""
        now = time.monotonic() if now is None else now
        st = self._stats
        st[1 if hiss else 0] += sum(v * v for v in samples[::8]) * 8                # every 8th sample is enough
        st[3 if hiss else 2] += n
        self._spreads.append(self.hush.spread)
        if self._report_at is None:
            self._report_at = now
        if now - self._report_at < REPORT_S:
            return

        def dbfs(e: float, k: int) -> str:
            return f"{10 * math.log10(e / k / 32768 ** 2):.0f} dBFS" if k and e > 0 else "-"
        spreads = sorted(self._spreads)
        h = self.hush
        quiet = st[3] / (st[2] + st[3]) if st[2] + st[3] else 0.0
        log.info("receiver hiss: spread median %.2f, top %.2f (hiss below %.2f); level floor %s; quieter %.0f%% "
                 "of the time; came in hiss %s, loud %s", spreads[len(spreads) // 2], spreads[int(len(spreads) * 0.95)],
                 EVEN, f"{h.floor:.1f} dB" if h.floor is not None else "-", quiet * 100,
                 dbfs(st[1], st[3]), dbfs(st[0], st[2]))
        self._stats = [0.0, 0.0, 0, 0]
        self._spreads = []
        self._report_at = now
