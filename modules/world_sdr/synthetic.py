"""Synthetic spectrum for the v0.0.1 prototype. This is generated noise and peaks, NOT received radio."""
from __future__ import annotations

import asyncio
import math
import random
from collections.abc import AsyncIterator
from dataclasses import dataclass

from core.contracts import SDRBackend
from core.models import SpectrumFrame


@dataclass(frozen=True)
class Carrier:
    freq_hz: float
    width_hz: float
    level_db: float
    wobble: float = 0.0   # slow level variation, dB
    period_s: float = 7.0


DEFAULT_CARRIERS: tuple[Carrier, ...] = (
    Carrier(7_145_000, 3_200, -38, 4, 5.0),     # the marked "voice" signal
    Carrier(7_030_000, 400, -62, 6, 3.1),
    Carrier(7_074_000, 2_800, -58, 3, 11.0),
    Carrier(7_090_500, 2_400, -66, 5, 6.5),
    Carrier(7_182_000, 2_600, -64, 7, 9.0),
    Carrier(7_205_000, 5_000, -70, 4, 4.2),
    Carrier(7_240_000, 2_700, -60, 6, 8.3),
    Carrier(7_262_000, 900, -72, 5, 2.7),
    Carrier(7_288_000, 3_000, -67, 5, 12.5),
)


class SyntheticSpectrum:
    """Deterministic for a given seed; ``frame(t)`` depends only on time and the random stream."""

    def __init__(self, start_hz: float = 7_000_000, stop_hz: float = 7_300_000, bins: int = 512,
                 marker_hz: float = 7_145_000, noise_floor_db: float = -88.0, seed: int | None = 7,
                 carriers: tuple[Carrier, ...] = DEFAULT_CARRIERS) -> None:
        if bins < 16 or stop_hz <= start_hz:
            raise ValueError("invalid spectrum geometry")
        self.start_hz, self.stop_hz, self.bins = start_hz, stop_hz, bins
        self.marker_hz = marker_hz
        self.noise_floor_db = noise_floor_db
        self.carriers = carriers
        self._rng = random.Random(seed)
        self._prev: list[float] | None = None

    def freq_of(self, i: int) -> float:
        return self.start_hz + (self.stop_hz - self.start_hz) * i / (self.bins - 1)

    def frame(self, t: float) -> SpectrumFrame:
        rng = self._rng
        out: list[float] = []
        step = (self.stop_hz - self.start_hz) / (self.bins - 1)
        for i in range(self.bins):
            f = self.start_hz + step * i
            # band-shaped floor: slightly higher in the middle, like a real front-end
            x = (i / (self.bins - 1)) * 2 - 1
            floor = self.noise_floor_db + 4 * (1 - x * x) + rng.gauss(0, 3.4)
            power = 10 ** (floor / 10)
            for c in self.carriers:
                d = (f - c.freq_hz) / c.width_hz
                if abs(d) < 4:
                    lvl = c.level_db + c.wobble * math.sin(2 * math.pi * t / c.period_s + c.freq_hz)
                    shape = math.exp(-d * d * 2.2)
                    power += 10 ** (lvl / 10) * shape * (0.75 + 0.5 * rng.random())
            out.append(10 * math.log10(power))
        if self._prev is not None:     # light smoothing, analyzers average frames
            out = [0.7 * a + 0.3 * b for a, b in zip(out, self._prev)]
        self._prev = out
        return SpectrumFrame(self.start_hz, self.stop_hz, tuple(out), self.marker_hz, True, max(out))


class SyntheticSDRBackend(SDRBackend):
    """SDRBackend that yields synthetic frames at ``fps``. Runs on the AsyncRunner thread."""

    def __init__(self, generator: SyntheticSpectrum | None = None, fps: float = 18.0, prefill: int = 0) -> None:
        self.gen = generator or SyntheticSpectrum()
        self.fps = fps
        self.prefill = prefill      # frames sent at once on open, so the waterfall is not empty at start
        self.mode = "FM"
        self._open = False
        self._t = 0.0

    async def open(self, station_id: str | None = None) -> None:
        self._open = True

    async def close(self) -> None:
        self._open = False

    async def tune(self, frequency_hz: float, mode: str) -> None:
        if not self.gen.start_hz <= frequency_hz <= self.gen.stop_hz:
            raise ValueError("frequency outside the demo band")
        self.gen.marker_hz = frequency_hz
        self.mode = mode

    async def frames(self) -> AsyncIterator[SpectrumFrame]:
        period = 1.0 / self.fps
        for _ in range(self.prefill if self._t == 0 else 0):
            if not self._open:
                return
            yield self.gen.frame(self._t)
            self._t += period
            await asyncio.sleep(0)
        while self._open:
            yield self.gen.frame(self._t)
            self._t += period
            await asyncio.sleep(period)
