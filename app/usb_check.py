"""``linux-waves --usb-check``: is the user's own USB receiver working? Lists it, opens it and measures what the antenna
hears, in a terminal and without a window. Receives only; keeps and sends nothing."""
from __future__ import annotations

import queue
import statistics
import threading
import time
from collections.abc import Callable
from typing import Any

from core.i18n import N_, _
from modules.world_sdr import rtlsdr
from modules.world_sdr.rtlsdr import RtlError
from modules.world_sdr.usb import explain

LOOKS = ((N_("Railway"), (150.35e6,), "FM"), (N_("Ports and ships"), (156.6e6,), "FM"),
         (N_("Airports"), tuple(119e6 + i * 2e6 for i in range(9)), "AM"))
BROADCAST = tuple(88.5e6 + i * 2e6 for i in range(10))        # strong everywhere: shows that the antenna works at all
LOOK_S = 0.35
SETTLE = 3                    # pieces to throw away after the tuner has moved
SIGNAL_DB = 10.0
ENOUGH_BROADCAST_DB = 15.0


class Listener:
    """Samples of an open receiver, one look at a frequency at a time."""

    def __init__(self, dev: Any) -> None:
        self.dev = dev
        self.pieces: queue.Queue = queue.Queue(200)
        self.error: RtlError | None = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        try:
            self.dev.stream(lambda raw: self.pieces.full() or self.pieces.put(raw))
        except RtlError as exc:
            self.error = exc
        self.pieces.put(None)

    def _piece(self) -> bytes:
        try:
            raw = self.pieces.get(timeout=5.0)
        except queue.Empty:
            raw = None
        if raw is None:
            raise self.error or RtlError(rtlsdr.LOST, "no samples")
        return raw

    def rate(self, seconds: float = 1.0) -> float:
        """Samples a second that really arrive."""
        self._piece()
        began, n = time.monotonic(), 0
        while (spent := time.monotonic() - began) < seconds:
            n += len(self._piece()) // 2
        return n / spent

    def look(self, center: float, mode: str) -> tuple[list[float], float]:
        """(strongest level of every point, processor time per second of signal)"""
        from modules.world_sdr import dsp
        self.dev.set_center(center)
        while not self.pieces.empty():
            self._piece()
        for _i in range(SETTLE):
            self._piece()
        pipe = dsp.Pipeline(center, center + 300e3, mode, fps=1000)
        best: list[float] = []
        work, signal = 0.0, 0.0
        while signal < LOOK_S:
            raw = self._piece()
            began = time.thread_time()
            block = pipe.feed(raw)
            work += time.thread_time() - began
            signal += len(raw) / 2 / dsp.RATE
            best = [max(a, b) for a, b in zip(best, block.bins)] if best else list(block.bins)
        return best, work / signal

    def stop(self) -> None:
        self.dev.cancel()
        self.thread.join(3.0)
        if not self.thread.is_alive():
            self.dev.close()


def strongest(rows: list[tuple[float, list[float]]]) -> tuple[float, float, float]:
    """(Hz, dB above the noise, noise) of the strongest signal in several looks: (middle of the window, levels)."""
    from modules.world_sdr.dsp import spectrum_span
    out = (0.0, -1.0, 0.0)
    for center, bins in rows:
        noise = statistics.median(bins)
        lo, hi = spectrum_span(center)
        step, middle = (hi - lo) / (len(bins) - 1), len(bins) // 2
        for i, level in enumerate(bins):
            if abs(i - middle) > 3 and level - noise > out[1]:      # the middle may hold the receiver's own false signal
                out = (lo + i * step, level - noise, noise)
    return out


def main(say: Callable[[str], None] = print, plugged=rtlsdr.plugged, open_device=rtlsdr.RtlDevice,
         available=rtlsdr.available) -> int:
    """0: it works. 1: it does not, and the last line says what to do."""
    def bad(text: str) -> int:
        say("✗ " + text)
        return 1
    say(_("Linux Waves: check of your own USB receiver. It only listens; nothing is recorded or sent."))
    found = plugged()
    for d in found:
        say("✓ " + _("Plugged in: {model}, serial number {serial}, port {port}").format(model=d.title, serial=d.serial or "–",
                                                                                        port=d.path))
    if not found:
        return bad(_("No RTL-SDR receiver is plugged in. Plug it straight into the computer, not through a hub."))
    if not available():
        return bad(explain(rtlsdr.LIBRARY))
    say("✓ " + _("The driver library is installed."))
    try:
        from modules.world_sdr import dsp
    except ImportError:
        return bad(_("The Python library NumPy is missing (package python3-numpy)."))
    dev = listener = None
    try:
        dev = open_device(0)
        lo, hi = dev.range_hz
        say("✓ " + _("Opened. Tuner {tuner}, {lo:.1f}–{hi:.0f} MHz").format(tuner=rtlsdr.TUNERS.get(dev.tuner, "?"), lo=lo / 1e6,
                                                                           hi=hi / 1e6))
        dev.set_sample_rate(dsp.RATE)
        dev.set_gain(None)
        dev.set_center(BROADCAST[0])
        listener = Listener(dev)
        rate = listener.rate()
        share = 100 * rate / dsp.RATE
        ok = share > 97
        say(("✓ " if ok else "✗ ") + _("Samples arrive at {share:.0f}% of the full speed").format(share=share))
        if not ok:
            say("  " + _("Some are lost on the way: try another USB port, without a hub."))
        hz, above, noise = strongest([(c, listener.look(c, "WFM")[0]) for c in BROADCAST])
        antenna = above >= ENOUGH_BROADCAST_DB
        say(("✓ " if antenna else "✗ ") + _("FM broadcast: the strongest at {mhz:.1f} MHz, {db:.0f} dB above the noise").format(
            mhz=hz / 1e6, db=above))
        if not antenna:
            say("  " + _("That is little: check that the antenna is screwed on, and put it by a window."))
        load = 0.0
        for title, centers, mode in LOOKS:
            rows = []
            for c in centers:
                bins, work = listener.look(c, mode)
                rows.append((c, bins))
                load = max(load, work)
            hz, above, noise = strongest(rows)
            say("• " + (_("{service}: something at {mhz:.3f} MHz, {db:.0f} dB above the noise") if above >= SIGNAL_DB else
                        _("{service}: quiet now (noise {noise:.0f} dB). That is normal: calls are short.")).format(
                            service=_(title), mhz=hz / 1e6, db=above, noise=noise))
        say("• " + _("The computer needs at most {load:.0f}% of one processor core for it.").format(load=100 * load))
        if load > 0.8:
            return bad(_("This computer is too slow for it."))
        if not ok or not antenna:
            return bad(_("The receiver answers, but something above needs attention."))
        say("✓ " + _("It works. Open Linux Waves and press Listen."))
        return 0
    except RtlError as exc:
        return bad(explain(exc.reason) + f" ({exc})")
    finally:
        if listener is not None:
            listener.stop()
        elif dev is not None:
            dev.close()
