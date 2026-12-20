"""Scan the band the analyser shows (v0.0.6): find where a signal is, tune there, stop when one is heard.

Works on the spectrum rows the receiver already sends (no extra requests): the noise floor is the median of
the row, a signal is energy a set number of dB above it. Started only by the user (the Scan button), and only
inside the span of the receiver the user connected to: an OpenWebRX tuner is not moved to another band."""
from __future__ import annotations

from core.models import SpectrumFrame

SENSITIVITY_DB = {"low": 15.0, "medium": 10.0, "high": 6.0}


def noise_floor(frame: SpectrumFrame) -> float:
    b = sorted(frame.bins)
    return b[len(b) // 2] if b else -120.0


def _index(frame: SpectrumFrame, hz: float) -> float:
    n = len(frame.bins)
    return (hz - frame.start_hz) / (frame.stop_hz - frame.start_hz) * (n - 1)


def level_at(frame: SpectrumFrame, hz: float, width_hz: float) -> float:
    """Strongest bin within ±width/2 of hz, in dB above the floor (0 if hz is outside the row)."""
    n = len(frame.bins)
    if n < 8 or not frame.start_hz <= hz <= frame.stop_hz:
        return 0.0
    half = max(1, int(width_hz / 2 / ((frame.stop_hz - frame.start_hz) / (n - 1))))
    i = round(_index(frame, hz))
    lo, hi = max(0, i - half), min(n, i + half + 1)
    return max(frame.bins[lo:hi]) - noise_floor(frame)


def signals(frame: SpectrumFrame, threshold_db: float, min_gap_hz: float) -> list[float]:
    """Frequencies of the signals in the row, strongest bin of each, low to high."""
    n = len(frame.bins)
    if n < 8 or frame.stop_hz <= frame.start_hz:
        return []
    floor = noise_floor(frame)
    bin_hz = (frame.stop_hz - frame.start_hz) / (n - 1)
    out: list[tuple[float, float]] = []          # (hz, db)
    run_best = -1
    for i, v in enumerate(frame.bins + (floor,)):
        if i < n and v >= floor + threshold_db:
            if run_best < 0 or v > frame.bins[run_best]:
                run_best = i
        elif run_best >= 0:
            hz = frame.start_hz + run_best * bin_hz
            if out and hz - out[-1][0] < min_gap_hz:
                if frame.bins[run_best] > out[-1][1]:
                    out[-1] = (hz, frame.bins[run_best])
            else:
                out.append((hz, frame.bins[run_best]))
            run_best = -1
    return [hz for hz, _db in out]


def next_target(frame: SpectrumFrame, current_hz: float, threshold_db: float, step_hz: float,
                limits: tuple[float, float] | None = None) -> float:
    """Where to listen next: the next signal above the current frequency (wrapping round), on the step grid;
    with no signal in the row, one step up (wrapping at the top). Never outside the row or the limits."""
    lo, hi = frame.start_hz, frame.stop_hz
    if limits and limits[1] > limits[0]:
        lo, hi = max(lo, limits[0]), min(hi, limits[1])
    found = [f for f in signals(frame, threshold_db, max(step_hz, 2000.0)) if lo <= f <= hi]

    def grid(f: float) -> float:
        return min(hi, max(lo, round(f / step_hz) * step_hz))
    ahead = [f for f in found if grid(f) > current_hz + step_hz / 2]
    if ahead:
        return grid(ahead[0])
    if found:
        return grid(found[0])
    nxt = (round(current_hz / step_hz) + 1) * step_hz
    return grid(nxt) if nxt <= hi else grid(lo)
