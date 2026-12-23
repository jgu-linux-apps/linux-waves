"""From the raw samples of the user's own USB receiver to sound, signal level and spectrum rows (NumPy).

2.4 million I/Q samples a second come in. One channel is cut out in two steps (2.4 MS/s -> 48 kHz -> 24 kHz), demodulated
and played at 12 kHz, the rate OpenWebRX sends too and ``modules/audio/hush.py`` was tuned on. Broadcast FM: 240 kHz, then
48 kHz sound. The shift to the channel is built into the first filter, so the fast part has no oscillator: only the slow
output is turned.

Levels are dB relative to the receiver's full scale, never dBm: such a receiver is not calibrated."""
from __future__ import annotations

import os
from collections import deque
from dataclasses import dataclass

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")     # small products: more threads only burn processor time
import numpy as np  # noqa: E402

RATE = 2_400_000
WINDOW_HZ = 2_000_000              # the part of it that is shown and used: the edges are weak and hold mirror images
FFT_N = 2400                       # 1 kHz per point
BINS = 1000                        # 2 kHz each
AUDIO_RATE, WFM_AUDIO_RATE = 12_000, 48_000
SPECTRUM_FPS = 10.0

# mode -> (low, high) edge of the channel around the tuned frequency
CHANNEL = {"AM": (-4000, 4000), "AMN": (-2500, 2500), "FM": (-7000, 7000), "USB": (300, 3000), "LSB": (-3000, -300),
           "CW": (500, 1100), "WFM": (-100_000, 100_000)}
MODES = tuple(CHANNEL)


def lowpass(cut: float, stop: float, rate: float, att_db: float = 70.0) -> np.ndarray:
    """Kaiser-window low pass: flat to ``cut``, down by ``att_db`` from ``stop``."""
    n = int(np.ceil((att_db - 8) / (2.285 * 2 * np.pi * (stop - cut) / rate))) | 1
    t = np.arange(n) - n // 2
    fc = (cut + stop) / 2 / rate
    h = 2 * fc * np.sinc(2 * fc * t) * np.kaiser(n, 0.1102 * (att_db - 8.7))
    return h / h.sum()


def audio_filter(rate: float, lo: float, hi: float, tau_s: float = 0.0, n: int = 401) -> np.ndarray:
    """Band pass for speech or music with the receiver side of the FM pre-emphasis (``tau_s``; 1 at 1 kHz)."""
    f = np.fft.rfftfreq(8192, 1 / rate)
    gain = ((f >= lo) & (f <= hi)).astype(float)
    if tau_s:
        def roll(x):
            return 1 / np.sqrt(1 + (2 * np.pi * x * tau_s) ** 2)
        gain *= roll(np.maximum(f, lo)) / roll(1000.0)
    h = np.roll(np.fft.irfft(gain), n // 2)[:n]
    return h * np.hamming(n)


class Decimator:
    """Filter and keep every ``step``-th sample of a stream that comes in pieces of any length.

    ``shift``: this frequency (cycles per sample) becomes zero. ``around``: the filter's middle without shifting."""

    def __init__(self, taps: np.ndarray, step: int, shift: float = 0.0, around: float = 0.0) -> None:
        self.step = step
        self.blocks = -(-len(taps) // step)
        self._h = np.concatenate([taps, np.zeros(self.blocks * step - len(taps))])
        self._tail: np.ndarray | None = None
        self._phase = 0.0
        self.around = around
        self.set_shift(shift)

    def set_shift(self, shift: float) -> None:
        self.shift = shift
        f = shift + self.around
        if f:
            g = (self._h * np.exp(-2j * np.pi * f * np.arange(len(self._h)))).astype(np.complex64)
        else:
            g = self._h.astype(np.float32)
        self._g = g.reshape(self.blocks, self.step)

    def feed(self, x: np.ndarray) -> np.ndarray:
        if self._tail is not None and len(self._tail):
            x = np.concatenate([self._tail, x])
        m = (len(x) - self.blocks * self.step) // self.step + 1
        if m <= 0:
            self._tail = x.copy()
            return x[:0]
        rows = x[:(m + self.blocks - 1) * self.step].reshape(-1, self.step)
        g = self._g if np.iscomplexobj(self._g) or not np.iscomplexobj(x) else self._g.astype(np.complex64)
        y = rows[:m] @ g[0]
        for k in range(1, self.blocks):
            y += rows[k:k + m] @ g[k]
        self._tail = x[m * self.step:].copy()
        if self.shift:
            turn = self.shift * self.step
            y = y * np.exp(-2j * np.pi * (self._phase + turn * np.arange(m))).astype(np.complex64)
            self._phase = (self._phase + turn * m) % 1.0
        return y


def to_iq(raw: bytes) -> np.ndarray:
    """Unsigned 8-bit pairs -> complex, full scale 1."""
    x = np.frombuffer(raw, np.uint8, count=len(raw) // 2 * 2).astype(np.float32)
    x -= 127.5
    x /= 127.5
    return x.view(np.complex64)


_WINDOW = np.blackman(FFT_N).astype(np.float32)


def spectrum(iq: np.ndarray) -> tuple[float, ...]:
    """BINS levels over the middle WINDOW_HZ; the mean of many short transforms, so that empty air is a flat line.
    The receiver's own direct current (a false line in the middle) is taken out."""
    n = len(iq) // FFT_N
    if n == 0:
        return ()
    seg = iq[:n * FFT_N].reshape(n, FFT_N)
    seg = (seg - seg.mean()) * _WINDOW
    power = (np.abs(np.fft.fft(seg, axis=1)) ** 2).mean(axis=0) / _WINDOW.sum() ** 2
    power = np.fft.fftshift(power)
    skip = (FFT_N - 2 * BINS) // 2
    pairs = power[skip:skip + 2 * BINS].reshape(BINS, 2).max(axis=1)
    return tuple((10 * np.log10(pairs + 1e-15)).tolist())


def spectrum_span(center_hz: float) -> tuple[float, float]:
    """Frequencies of the first and last level of ``spectrum``."""
    width = RATE / FFT_N
    start = center_hz - BINS * width + width / 2
    return start, start + (BINS - 1) * 2 * width


class Demodulator:
    """One channel ``offset_hz`` from the middle of the receiver's window."""

    def __init__(self, mode: str, offset_hz: float) -> None:
        lo, hi = CHANNEL[mode]
        self.mode = mode
        self.wide = mode == "WFM"
        self.audio_rate = WFM_AUDIO_RATE if self.wide else AUDIO_RATE
        if self.wide:
            self.rate = RATE // 10
            self._first = Decimator(lowpass(100e3, 140e3, RATE, 60.0), 10)
            self._channel = None
            self._audio = Decimator(audio_filter(self.rate, 30, 15_000, 50e-6), 5)
        else:
            self.rate = RATE // 100
            self._first = Decimator(lowpass(8e3, 40e3, RATE), 50)
            half, middle = (hi - lo) / 2, (hi + lo) / 2
            edge = 3500 if mode == "FM" else 1200 if mode in ("AM", "AMN") else 300
            self._channel = Decimator(lowpass(half, half + edge, RATE / 50, 60.0), 2, around=middle / (RATE / 50))
            self._audio = Decimator(audio_filter(self.rate, *{"FM": (270, 3400, 530e-6), "AM": (120, 4000)}.get(
                mode, (200, 3200))), 2)
        self.set_offset(offset_hz)
        self._last = np.complex64(0)
        self._carrier = 0.0

    def set_offset(self, offset_hz: float) -> None:
        self._first.set_shift(offset_hz / RATE)

    def feed(self, iq: np.ndarray) -> tuple[np.ndarray, float | None]:
        """(sound -1..1, level of the channel in dB of full scale or None)"""
        z = self._first.feed(iq)
        if self._channel is not None:
            z = self._channel.feed(z)
        if not len(z):
            return np.zeros(0, np.float32), None
        level = 10 * float(np.log10(np.mean(np.abs(z) ** 2) + 1e-15))
        if self.mode in ("FM", "WFM"):
            before = np.concatenate([[self._last], z[:-1]])
            self._last = z[-1]
            hz = np.angle(z * np.conj(before)) * (self.rate / (2 * np.pi))
            sound = hz * (0.5 / 75e3 if self.wide else 0.6 / 5e3)       # the largest usual deviation
        elif self.mode in ("AM", "AMN"):
            sound = self._steady(np.abs(z), 0.45)
        else:
            sound = self._steady(z.real, 0.2, np.abs(z))
        return self._audio.feed(sound.astype(np.float32)), level

    def _steady(self, x: np.ndarray, loud: float, size: np.ndarray | None = None) -> np.ndarray:
        """The same loudness for strong and weak stations: down at once, up slowly."""
        now = float(np.mean(x if size is None else size)) + 1e-9
        old = max(self._carrier or now, now)
        self._carrier = old + 0.15 * (now - old)
        return x / np.linspace(old, self._carrier, len(x)) * loud


def pcm_s16le(sound: np.ndarray) -> bytes:
    return (np.clip(sound, -1, 1) * 32000).astype("<i2").tobytes()


@dataclass(frozen=True)
class Block:
    """What one piece of samples gave."""
    pcm: bytes
    rate: int
    level: float | None
    bins: tuple[float, ...]        # () when no row was due
    center_hz: float
    marker_hz: float


class Pipeline:
    """The worker's side: raw pieces in, ``Block`` out. ``tune`` may come from another thread between two pieces."""

    def __init__(self, center_hz: float, hz: float, mode: str, fps: float = SPECTRUM_FPS) -> None:
        self._every = int(RATE / fps) if fps else 0
        self._due = 0
        self.want_spectrum = True
        self._skip = 0
        self._center, self._hz = center_hz, hz
        self._demod = Demodulator(mode, hz - center_hz)
        self._jobs: deque[tuple[float, float, str, int]] = deque(maxlen=1)       # only the newest counts

    def tune(self, center_hz: float, hz: float, mode: str, skip: int = 0) -> None:
        """``skip``: pieces to throw away, received before the tuner had moved."""
        self._jobs.append((center_hz, hz, mode, skip))

    def feed(self, raw: bytes) -> Block | None:
        if self._jobs:
            self._center, self._hz, mode, self._skip = self._jobs.pop()
            self._demod = Demodulator(mode, self._hz - self._center)
        if self._skip > 0:
            self._skip -= 1
            return None
        iq = to_iq(raw)
        sound, level = self._demod.feed(iq)
        self._due -= len(iq)
        bins: tuple[float, ...] = ()
        if self.want_spectrum and self._every and self._due <= 0:
            self._due = self._every
            bins = spectrum(iq)
        return Block(pcm_s16le(sound), self._demod.audio_rate, level, bins, self._center, self._hz)
