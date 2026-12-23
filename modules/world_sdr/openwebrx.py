"""OpenWebRX adapter (v0.0.6): real audio, S-meter and spectrum from one OpenWebRX / OpenWebRX+ receiver.

OpenWebRX receivers are usually RTL-SDR or SDRplay based and reach VHF/UHF (airband, marine, rail, ham…),
which KiwiSDR (0–30 MHz) cannot. Protocol, as used by the receiver's own web client (jketterl/openwebrx:
owrx/connection.py, owrx/dsp.py, htdocs/openwebrx.js, htdocs/lib/AudioEngine.js):

* HTTP ``GET <base>/status.json``: name, location, GPS, ``max_clients``, version and the bands ("profiles")
  of every SDR, each with ``center_freq`` and ``sample_rate``.
* WebSocket ``<base>/ws/``. The client sends ``SERVER DE CLIENT client=… type=receiver`` and the server
  answers ``CLIENT DE SERVER server=openwebrx version=…``. Then the client sends JSON:
  ``connectionproperties`` (output_rate, hd_output_rate), ``dspcontrol`` (params: mod, offset_freq, low_cut,
  high_cut, squelch_level; action: start) and ``selectprofile`` (switch band).
* The server sends JSON (``config`` in pieces, ``profiles``, ``smeter``, ``clients``, ``backoff`` when full,
  ``sdr_error``…) and binary frames whose first byte is the type: 1 spectrum row, 2 audio (12 kHz),
  3 secondary spectrum, 4 "HD" audio (48 kHz, used for WFM).
* ``audio_compression`` and ``fft_compression`` are chosen by the receiver's owner: "adpcm" (IMA ADPCM, see
  modules/audio/ima_adpcm.py) or "none" (S16LE audio, float32 spectrum).

The tuner of an OpenWebRX receiver is shared: every listener hears a slice of the one band it is on, and a
band switch (``selectprofile``) retunes it for everybody. Linux Waves therefore never switches the band on its
own: tune() stays inside the current band and select_band() is only called for an explicit user choice.

Rules kept here (as for KiwiSDR): one address, one connection attempt, no retries in a loop, no scanning, the
receiver's user limit is respected (``backoff`` ends the attempt). Levels are relative to the receiver's full
scale, so they are reported in dB, never as dBm."""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import math
import re
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Any

from core.contracts import AudioSink, BackendError, ReceiverBackend
from core.i18n import _
from core.models import ReceiverBand, ReceiverInfo, ReceiverState, ReceiverStatus, SpectrumFrame
from core.version import APP_NAME, VERSION
from modules.audio.ima_adpcm import FFT_PAD, ImaAdpcmDecoder, pcm_s16le

log = logging.getLogger(__name__)

OPEN_TIMEOUT_S = 8.0
STATUS_TIMEOUT_S = 6.0
HANDSHAKE_TIMEOUT_S = 6.0
CONFIG_TIMEOUT_S = 10.0
FIRST_AUDIO_TIMEOUT_S = 15.0
AUDIO_RATE = 12_000
HD_AUDIO_RATE = 48_000
SPECTRUM_MAX_FPS = 12.0
SPECTRUM_BINS = 1024           # rows are reduced to this many bins (peak of each group) for the analyser
OPEN_SQUELCH = -150            # the web client's "squelch off"
MAX_STATUS_BYTES = 512 * 1024

# Linux Waves mode -> (OpenWebRX modulation, low cut Hz, high cut Hz); cuts as in owrx/modes.py
OWRX_MODES: dict[str, tuple[str, int, int]] = {
    "AM": ("am", -4000, 4000),
    "AMN": ("am", -2500, 2500),
    "USB": ("usb", 300, 3000),
    "LSB": ("lsb", -3000, -300),
    "CW": ("cw", 700, 900),
    "FM": ("nfm", -4000, 4000),
    "WFM": ("wfm", -75000, 75000),
}
_FROM_OWRX = {"am": "AM", "usb": "USB", "lsb": "LSB", "cw": "CW", "nfm": "FM", "wfm": "WFM"}

_HOST = re.compile(r"^(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}"
                   r"[A-Za-z0-9])?)*$|^\[[0-9A-Fa-f:.]+\]$")
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


# ---------------------------------------------------------------- addresses
def normalize_url(text: str) -> str:
    """'sp2sdk.pl', 'https://sp2sdk.pl', 'http://host:8073/websdr' -> base URL ending in '/'.

    Without a scheme http:// is assumed (most receivers on a :8073 port); the user can type https://."""
    t = (text or "").strip()
    if not t:
        raise ValueError(_("Enter the receiver address"))
    if "://" not in t:
        t = "http://" + t
    u = urllib.parse.urlsplit(t)
    if u.scheme not in ("http", "https"):
        raise ValueError(_("Only http:// and https:// receiver addresses are supported"))
    host = u.hostname or ""
    if not host or not _HOST.match(host if ":" not in host else f"[{host}]"):
        raise ValueError(_("Not a valid receiver address: {text}").format(text=text.strip()[:80]))
    try:
        port = u.port
    except ValueError as exc:
        raise ValueError(_("Not a valid port in {text}").format(text=text.strip()[:80])) from exc
    if u.username or u.password:
        raise ValueError(_("Addresses with a user name or password are not supported"))
    netloc = (f"[{host}]" if ":" in host else host.lower()) + (f":{port}" if port else "")
    path = u.path or "/"
    for suffix in ("status.json", "ws/", "ws", "index.html"):
        if path.endswith("/" + suffix):
            path = path[: -len(suffix)]
    if not path.endswith("/"):
        path += "/"
    return urllib.parse.urlunsplit((u.scheme, netloc, path, "", ""))


def ws_url(base: str) -> str:
    u = urllib.parse.urlsplit(base)
    return urllib.parse.urlunsplit(("wss" if u.scheme == "https" else "ws", u.netloc, u.path + "ws/", "", ""))


def _text(value: object, limit: int = 120) -> str:
    return re.sub(r"\s+", " ", _CTRL.sub(" ", str(value or ""))).strip()[:limit]


def _num(value: object) -> float | None:
    try:
        f = float(value)          # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


# ---------------------------------------------------------------- status.json
def parse_status_json(text: str) -> ReceiverInfo:
    try:
        d = json.loads(text)
    except ValueError as exc:
        raise BackendError(_("This address does not answer like an OpenWebRX receiver")) from exc
    if not isinstance(d, dict) or not isinstance(d.get("receiver"), dict):
        raise BackendError(_("This address does not answer like an OpenWebRX receiver"))
    rx = d["receiver"]
    lat = lon = None
    gps = rx.get("gps")
    if isinstance(gps, dict):
        la, lo = _num(gps.get("lat")), _num(gps.get("lon"))
        if la is not None and lo is not None and -90 <= la <= 90 and -180 <= lo <= 180 \
                and (abs(la) > 1e-3 or abs(lo) > 1e-3):
            lat, lon = la, lo
    bands: list[ReceiverBand] = []
    for sdr in d.get("sdrs") or []:
        if not isinstance(sdr, dict):
            continue
        sdr_name = _text(sdr.get("name"), 60)
        for p in sdr.get("profiles") or []:
            if not isinstance(p, dict):
                continue
            cf, sr = _num(p.get("center_freq")), _num(p.get("sample_rate"))
            if cf is None or sr is None or cf <= 0 or sr <= 0:
                continue
            name = _text(p.get("name"), 60)
            bands.append(ReceiverBand("", f"{sdr_name} {name}".strip(), cf - sr / 2, cf + sr / 2))
        if len(bands) >= 200:
            break
    lo_hz = min((b.start_hz for b in bands), default=0.0)
    hi_hz = max((b.stop_hz for b in bands), default=0.0)
    users_max = int(_num(d.get("max_clients")) or 0)
    return ReceiverInfo(name=_text(rx.get("name")) or "OpenWebRX", location=_text(rx.get("location")),
                        users=0, users_max=max(0, users_max), min_hz=max(0.0, lo_hz), max_hz=hi_hz,
                        lat=lat, lon=lon, version=_text(d.get("version"), 40), kind="openwebrx",
                        bands=tuple(bands))


def reduce_bins(values: list[float], n: int = SPECTRUM_BINS) -> tuple[float, ...]:
    """Peak of each group, so narrow carriers stay visible after the reduction."""
    if len(values) <= n:
        return tuple(values)
    step = len(values) / n
    return tuple(max(values[int(i * step):max(int(i * step) + 1, int((i + 1) * step))]) for i in range(n))


def fft_row(payload: bytes, compression: str) -> list[float]:
    if compression == "adpcm":
        dec = ImaAdpcmDecoder()
        return [v / 100.0 for v in dec.decode(payload)[FFT_PAD:]]
    usable = len(payload) // 4 * 4
    return [v for v in struct.unpack(f"<{usable // 4}f", payload[:usable]) if math.isfinite(v)]


# ---------------------------------------------------------------- network defaults
class ProbeError(BackendError):
    def __init__(self, message: str, reachable: bool) -> None:
        super().__init__(message)
        self.reachable = reachable


def fetch_status_sync(base: str, timeout: float = STATUS_TIMEOUT_S) -> str:
    req = urllib.request.Request(base + "status.json",
                                 headers={"User-Agent": f"{APP_NAME.replace(' ', '')}/{VERSION}",
                                          "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:      # noqa: S310 (user-chosen http(s) receiver)
        data = resp.read(MAX_STATUS_BYTES + 1)
    if len(data) > MAX_STATUS_BYTES:
        raise ValueError("status.json too large")
    return data.decode("utf-8", "replace")


StatusFetcher = Callable[[str], Awaitable[str]]
Connector = Callable[[str], Any]


async def _default_fetch(base: str) -> str:
    return await asyncio.to_thread(fetch_status_sync, base)


def _default_connect(uri: str):
    from websockets.asyncio.client import connect as plain

    class connect(plain):
        def process_redirect(self, exc):
            """Receivers that moved to https answer with an https:// address, which the library does not take as a
            WebSocket one. It still decides whether the redirect is safe (never from wss to ws)."""
            headers = getattr(getattr(exc, "response", None), "headers", None)
            target = headers.get("Location") if headers is not None else None
            if target and target.lower().startswith("http"):
                del headers["Location"]
                headers["Location"] = "ws" + target[4:]
            return super().process_redirect(exc)
    # the server pings every 30 s; the library answers pings by itself
    return connect(uri, open_timeout=OPEN_TIMEOUT_S, ping_interval=None, compression=None, max_size=2 ** 21,
                   user_agent_header=f"{APP_NAME.replace(' ', '')}/{VERSION}")


async def probe_status(base: str, fetch: StatusFetcher | None = None) -> ReceiverInfo:
    fetch = fetch or _default_fetch
    try:
        text = await asyncio.wait_for(fetch(base), STATUS_TIMEOUT_S + 1)
    except (asyncio.TimeoutError, TimeoutError) as exc:
        raise ProbeError(_("The receiver did not answer (time-out)"), reachable=False) from exc
    except urllib.error.HTTPError as exc:
        exc.close()
        raise ProbeError(_("The receiver answered with HTTP error {code}").format(code=exc.code),
                         reachable=True) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise ProbeError(_("Cannot reach the receiver: {reason}").format(
            reason=getattr(exc, "reason", exc)), reachable=False) from exc
    except ValueError as exc:
        raise ProbeError(_("This address does not answer like an OpenWebRX receiver"), reachable=True) from exc
    try:
        return parse_status_json(text)
    except BackendError as exc:
        raise ProbeError(str(exc), reachable=True) from exc


# ---------------------------------------------------------------- receiver
class OpenWebRXReceiver(ReceiverBackend):
    kind = "openwebrx"
    modes = tuple(OWRX_MODES)

    def __init__(self, on_state: Callable[[ReceiverState], None], sink: AudioSink, *,
                 fetch_status: StatusFetcher | None = None, connect: Connector | None = None,
                 on_spectrum: Callable[[SpectrumFrame | None, str], None] | None = None,
                 first_audio_timeout_s: float = FIRST_AUDIO_TIMEOUT_S, config_timeout_s: float = CONFIG_TIMEOUT_S,
                 spectrum_max_fps: float = SPECTRUM_MAX_FPS, ident: str = "linuxwaves") -> None:
        self._on_state = on_state
        self._sink = sink
        self._fetch = fetch_status or _default_fetch
        self._connect = connect or _default_connect
        self._on_spectrum = on_spectrum
        self.spectrum_enabled = on_spectrum is not None
        self._first_audio_timeout_s = first_audio_timeout_s
        self._config_timeout_s = config_timeout_s
        self._fft_min_dt = 1.0 / spectrum_max_fps if spectrum_max_fps > 0 else 0.0
        self._ident = re.sub(r"[^A-Za-z0-9_.-]", "_", ident)[:32] or "linuxwaves"
        self._ws: Any = None
        self._tasks: list[asyncio.Task] = []
        self._closing = False
        self._gen = 0
        self.state = ReceiverState()
        self.sent: list[dict | str] = []      # messages sent (tests and the log)
        self.packets = 0                      # audio frames received
        self.fft_frames = 0
        self.spectrum_message = ""
        self._reset_session()

    def _reset_session(self) -> None:
        self.config: dict[str, Any] = {}
        self.profiles: list[tuple[str, str]] = []     # (id, name) as the receiver sent them
        self._dsp_started = False
        self._dsp_sdr = ""                     # device the audio was started on
        self._target: tuple[float, str] | None = None      # (hz, mode) asked for together with a band switch
        self._want_start_freq = False          # after our own band switch: go to the band's start frequency
        self._notice = ""                      # shown instead of "Receiving" when the first audio arrives
        self._sink_rate = 0
        self._audio_dec = ImaAdpcmDecoder()
        self._hd_dec = ImaAdpcmDecoder()
        self._last_level_pub = 0.0
        self._fft_last = 0.0
        self._config_event = asyncio.Event() if _has_loop() else None

    # ---------------------------------------------------------------- state
    def _set(self, **changes: Any) -> None:
        self.state = replace(self.state, **changes)
        try:
            self._on_state(self.state)
        except Exception:
            log.exception("receiver state callback failed")

    def _publish_spectrum(self, frame: SpectrumFrame | None, message: str = "") -> None:
        self.spectrum_message = message
        if self._on_spectrum is None:
            return
        try:
            self._on_spectrum(frame, message)
        except Exception:
            log.exception("spectrum callback failed")

    # ---------------------------------------------------------------- contract
    async def probe(self, address: str) -> ReceiverInfo:
        return await probe_status(normalize_url(address), self._fetch)

    async def open(self, address: str, frequency_khz: float, mode: str) -> None:
        if self._ws is not None or self._tasks:
            await self.close()
        self._gen += 1
        gen = self._gen
        self._closing = False
        try:
            base = normalize_url(address)
        except ValueError as exc:
            self._set(status=ReceiverStatus.ERROR, address=address, message=str(exc))
            return
        self._reset_session()
        self.packets = self.fft_frames = 0
        self.sent.clear()
        mode = mode if mode in OWRX_MODES else "AM"
        self._set(status=ReceiverStatus.CHECKING, address=base, message=_("Checking the receiver…"),
                  frequency_khz=frequency_khz, mode=mode, rssi_dbm=None, rssi_db=None, info=None,
                  sample_rate=0.0, band_id="", band_name="", band_lo_hz=0.0, band_hi_hz=0.0, bookmarks=(),
                  band_refused=False)
        try:
            info = await probe_status(base, self._fetch)
        except ProbeError as exc:
            if gen == self._gen:
                self._set(status=ReceiverStatus.ERROR, message=str(exc))
            return
        if gen != self._gen:
            return
        self._set(status=ReceiverStatus.CONNECTING, info=info, message=_("Connecting…"))
        ws = None
        try:
            ws = await asyncio.wait_for(self._connect(ws_url(base)), OPEN_TIMEOUT_S + 1)
            await ws.send(f"SERVER DE CLIENT client={self._ident} type=receiver")
            hello = await asyncio.wait_for(ws.recv(), HANDSHAKE_TIMEOUT_S)
            if not isinstance(hello, str) or not hello.startswith("CLIENT DE SERVER"):
                raise BackendError(_("This address does not answer like an OpenWebRX receiver"))
        except Exception as exc:
            if ws is not None:
                with contextlib.suppress(Exception):
                    await ws.close()
            if gen == self._gen:
                self._set(status=ReceiverStatus.ERROR, message=_("Cannot open the audio connection: {reason}")
                          .format(reason=_short(exc)))
            return
        if gen != self._gen:
            with contextlib.suppress(Exception):
                await ws.close()
            return
        self._ws = ws
        self.sent.append(f"SERVER DE CLIENT client={self._ident} type=receiver")
        with contextlib.suppress(Exception):    # a full receiver may already have closed: the reader says why
            await self._send({"type": "connectionproperties",
                              "params": {"output_rate": AUDIO_RATE, "hd_output_rate": HD_AUDIO_RATE}})
        self._tasks = [asyncio.create_task(self._reader(), name="owrx-reader"),
                       asyncio.create_task(self._watchdog(), name="owrx-watchdog")]

    async def tune(self, frequency_khz: float, mode: str) -> None:
        if mode not in OWRX_MODES:
            raise ValueError(_("Unsupported mode {mode}").format(mode=mode))
        hz = frequency_khz * 1000
        st = self.state
        if st.band_hi_hz > st.band_lo_hz and not st.band_lo_hz <= hz <= st.band_hi_hz:
            raise ValueError(_("{mhz:.4f} MHz is outside the band this receiver is on now ({lo:.3f}–{hi:.3f} MHz). "
                               "Choose another band of the receiver: that retunes it for every listener.").format(
                                   mhz=hz / 1e6, lo=st.band_lo_hz / 1e6, hi=st.band_hi_hz / 1e6))
        self._reset_level()
        self._target = None                    # a choice made by hand replaces one still waiting for its band
        self._set(frequency_khz=frequency_khz, mode=mode)
        if self._ws is not None and self._dsp_started:
            await self._send_dsp()

    async def select_band(self, band_id: str, frequency_khz: float = 0.0, mode: str = "") -> None:
        self._reset_level()
        """Switch the receiver to another band. Only for an explicit user choice: it retunes the receiver for
        every listener. With a frequency: go there instead of the band's start frequency."""
        if self._ws is None or not any(pid == band_id for pid, _n in self.profiles):
            raise ValueError(_("This receiver has no such band"))
        if self.state.band_refused:
            self._set(band_refused=False)
        self._target = (frequency_khz * 1000, mode if mode in OWRX_MODES else "AM") if frequency_khz else None
        self._want_start_freq = True
        await self._send({"type": "selectprofile", "params": {"profile": band_id}})

    async def set_spectrum(self, enabled: bool) -> None:
        self.spectrum_enabled = enabled and self._on_spectrum is not None
        if not self.spectrum_enabled:
            self._publish_spectrum(None, _("Analyser switched off"))

    async def close(self) -> None:
        self._gen += 1
        self._closing = True
        current = asyncio.current_task()
        tasks, self._tasks = self._tasks, []
        for t in tasks:
            if t is not current:
                t.cancel()
        for t in tasks:
            if t is not current:
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await t
        ws, self._ws = self._ws, None
        if ws is not None:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(ws.close(), 3)
        self._stop_sink()
        if self.fft_frames:
            self._publish_spectrum(None, "")
        if self.state.status not in (ReceiverStatus.DISCONNECTED, ReceiverStatus.BUSY, ReceiverStatus.ERROR):
            self._set(status=ReceiverStatus.DISCONNECTED, message=_("Disconnected"), rssi_dbm=None, rssi_db=None)

    # ---------------------------------------------------------------- internals
    def _reset_level(self) -> None:
        if (reset := getattr(self._sink, "reset_level", None)) is not None:
            reset()                            # another frequency: its noise floor is learnt again

    async def _send(self, msg: dict) -> None:
        if self._ws is None:
            return
        await self._ws.send(json.dumps(msg))
        self.sent.append(msg)
        del self.sent[:-50]

    async def _send_dsp(self) -> None:
        center = _num(self.config.get("center_freq"))
        if center is None:
            return
        omode, lc, hc = OWRX_MODES[self.state.mode]
        offset = int(round(self.state.frequency_khz * 1000 - center))
        await self._send({"type": "dspcontrol", "params": {"mod": omode, "low_cut": lc, "high_cut": hc,
                                                           "offset_freq": offset, "squelch_level": OPEN_SQUELCH}})

    def _stop_sink(self) -> None:
        if self._sink_rate:
            self._sink_rate = 0
            try:
                self._sink.stop()
            except Exception:
                log.exception("audio sink stop failed")

    async def _fail(self, message: str, status: ReceiverStatus = ReceiverStatus.ERROR) -> None:
        if self._closing:
            return
        self._set(status=status, message=message, rssi_dbm=None, rssi_db=None)
        await self.close()

    async def _reader(self) -> None:
        ws = self._ws
        try:
            async for frame in ws:
                if isinstance(frame, str):
                    if await self._on_text(frame):
                        return
                elif frame:
                    await self._on_binary(bytes(frame))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not self._closing:
                log.info("openwebrx connection error: %r", exc)
                await self._fail(_("Connection lost: {reason}").format(reason=_short(exc)))
            return
        if not self._closing:
            log.info("openwebrx closed by server: %s %s", getattr(ws, "close_code", None),
                     getattr(ws, "close_reason", ""))
            await self._fail(_("The receiver closed the connection (its session time limit or the owner)"),
                             status=ReceiverStatus.DISCONNECTED)

    async def _on_text(self, text: str) -> bool:
        if text.startswith("CLIENT DE SERVER"):
            return False
        try:
            msg = json.loads(text)
        except ValueError:
            return False
        if not isinstance(msg, dict):
            return False
        kind, value = msg.get("type"), msg.get("value")
        if kind == "backoff":
            n = self.state.info.users_max if self.state.info else 0
            await self._fail(_("All {n} places on this receiver are taken. Try again later.").format(n=n) if n else
                             _("This receiver is full. Try again later."), status=ReceiverStatus.BUSY)
            return True
        if kind == "sdr_error":
            await self._fail(_("The receiver reports a problem with its radio: {reason}").format(
                reason=_text(value, 160)))
            return True
        if kind == "demodulator_error":
            self._set(message=_("The receiver could not start this mode: {reason}").format(reason=_text(value, 160)))
        elif kind == "log_message" and "locked" in _text(value, 160).casefold():
            self._target = None
            self._set(band_refused=True, message=_("This receiver's tuner is locked: its band cannot be changed."))
        elif kind == "config" and isinstance(value, dict):
            await self._on_config(value)
        elif kind == "profiles" and isinstance(value, list):
            self.profiles = [(str(p.get("id", ""))[:200], _text(p.get("name"), 80)) for p in value
                             if isinstance(p, dict) and p.get("id")][:200]
            self._publish_bands()
        elif kind == "bookmarks" and isinstance(value, list):
            marks = []
            for b in value[:300]:
                hz = _num(b.get("frequency")) if isinstance(b, dict) else None
                name = _text(b.get("name"), 60) if isinstance(b, dict) else ""
                if hz and name:
                    marks.append((hz, name, _FROM_OWRX.get(str(b.get("modulation", "")).lower(), "")))
            self._set(bookmarks=tuple(sorted(marks)))
        elif kind == "smeter":
            level = _num(value)
            now = time.monotonic()
            if level is not None and level > 0 and (observe := getattr(self._sink, "observe", None)):
                observe(10 * math.log10(level))      # every level: it decides how loud the audio after it plays
            if level is not None and level > 0 and now - self._last_level_pub >= 0.2:
                self._last_level_pub = now
                self._set(rssi_db=10 * math.log10(level))
        elif kind == "clients":
            n = _num(value)
            if n is not None and self.state.info is not None:
                self._set(info=replace(self.state.info, users=int(n)))
        return False

    def _publish_bands(self) -> None:
        """Merge the ids from 'profiles' with the frequency ranges from status.json (same names)."""
        info = self.state.info
        if info is None:
            return
        ranges = {b.name: b for b in info.bands}
        bands = []
        for pid, name in self.profiles:
            r = ranges.get(name)
            bands.append(ReceiverBand(pid, name, r.start_hz if r else 0.0, r.stop_hz if r else 0.0))
        self._set(info=replace(info, bands=tuple(bands)))
        self._update_band_name()

    def _update_band_name(self) -> None:
        sdr, prof = self.config.get("sdr_id"), self.config.get("profile_id")
        if not sdr or not prof:
            return
        band_id = f"{sdr}|{prof}"
        name = next((n for pid, n in self.profiles if pid == band_id), "")
        if band_id != self.state.band_id:
            self._reset_level()                  # another band, maybe switched by another listener
        if band_id != self.state.band_id or name != self.state.band_name:
            self._set(band_id=band_id, band_name=name)

    async def _on_config(self, value: dict) -> None:
        old_center = _num(self.config.get("center_freq"))
        self.config.update(value)
        center, rate = _num(self.config.get("center_freq")), _num(self.config.get("samp_rate"))
        if center is None or rate is None or rate <= 0:
            return
        if self._config_event is not None:
            self._config_event.set()
        lo, hi = center - rate / 2, center + rate / 2
        band_changed = old_center is not None and abs(old_center - center) > 0.5
        self._set(band_lo_hz=lo, band_hi_hz=hi, sample_rate=float(HD_AUDIO_RATE if self.state.mode == "WFM"
                                                                   else AUDIO_RATE))
        self._update_band_name()
        hz = self.state.frequency_khz * 1000
        sdr = str(self.config.get("sdr_id") or "")
        # a server with several SDR devices drops the audio chain when the device changes: start it again
        restart = not self._dsp_started or sdr != self._dsp_sdr
        target = self._target if self._target is not None and lo <= self._target[0] <= hi else None
        if restart or band_changed or target is not None:
            message = ""
            if target is not None:
                self._target = None
                self._want_start_freq = False
                self._notice = ""
                self._set(frequency_khz=target[0] / 1000, mode=target[1], message=_("Receiving"))
            elif (band_changed or not self._dsp_started) and self._want_start_freq or not lo <= hz <= hi:
                start = _num(self.config.get("start_freq"))
                start_mode = _FROM_OWRX.get(str(self.config.get("start_mod", "")).lower())
                if start is None or not lo <= start <= hi:
                    start = center
                if not self._want_start_freq:
                    message = (_("Another listener switched this receiver to another band.") if band_changed else
                               _("Your frequency is outside the band this receiver is on; it starts where its owner "
                                 "set it."))
                self._set(frequency_khz=start / 1000, mode=start_mode or self.state.mode)
                self._want_start_freq = False
            await self._send_dsp()
            if restart:
                self._dsp_started, self._dsp_sdr = True, sdr
                self._audio_dec, self._hd_dec = ImaAdpcmDecoder(), ImaAdpcmDecoder()
                await self._send({"type": "dspcontrol", "action": "start"})
            if message:
                self._notice = message
                self._set(message=message)

    async def _on_binary(self, frame: bytes) -> None:
        kind, payload = frame[0], frame[1:]
        if kind in (2, 4):
            hd = kind == 4
            comp = str(self.config.get("audio_compression", "none"))
            if comp == "adpcm":
                pcm = pcm_s16le((self._hd_dec if hd else self._audio_dec).decode_with_sync(payload))
            else:
                pcm = payload[: len(payload) // 2 * 2]
            rate = HD_AUDIO_RATE if hd else AUDIO_RATE
            if self._sink_rate != rate:
                try:
                    if self._sink_rate:
                        self._sink.stop()
                    self._sink.start(rate, "S16LE")
                    self._sink_rate = rate
                except Exception as exc:
                    await self._fail(_("Audio output failed: {reason}").format(reason=_short(exc)))
                    return
                self._set(sample_rate=float(rate))
            self.packets += 1
            if self.state.status is not ReceiverStatus.CONNECTED:
                self._set(status=ReceiverStatus.CONNECTED, message=self._notice or _("Receiving"))
            if pcm:
                try:
                    self._sink.write(pcm)
                except Exception:
                    log.exception("audio sink write failed")
        elif kind == 1 and self.spectrum_enabled:
            now = time.monotonic()
            if self._fft_min_dt and now - self._fft_last < self._fft_min_dt:
                return
            center, rate = _num(self.config.get("center_freq")), _num(self.config.get("samp_rate"))
            if center is None or not rate:
                return
            self._fft_last = now
            values = fft_row(payload, str(self.config.get("fft_compression", "none")))
            if len(values) < 16:
                return
            bins = reduce_bins(values)
            self.fft_frames += 1
            self._publish_spectrum(SpectrumFrame(start_hz=center - rate / 2, stop_hz=center + rate / 2, bins=bins,
                                                 marker_hz=self.state.frequency_khz * 1000, synthetic=False,
                                                 peak_db=max(bins)), "")

    async def _watchdog(self) -> None:
        gen = self._gen
        if self._config_event is not None:
            try:
                await asyncio.wait_for(self._config_event.wait(), self._config_timeout_s)
            except (asyncio.TimeoutError, TimeoutError):
                if gen == self._gen and not self._closing:
                    await self._fail(_("The receiver sent no settings (is it an OpenWebRX receiver?)"))
                return
        await asyncio.sleep(self._first_audio_timeout_s)
        if gen == self._gen and self.packets == 0 and not self._closing:
            await self._fail(_("No audio from the receiver"))


def _has_loop() -> bool:
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


def _short(exc: BaseException) -> str:
    text = str(exc) or type(exc).__name__
    return text.splitlines()[0][:140]
