"""KiwiSDR adapter: real audio from one KiwiSDR receiver whose address the user typed.

Protocol (as used by the receiver's own web client and by kiwiclient):
* HTTP ``GET /status`` on the receiver port gives ``key=value`` lines (name, users, users_max, bands, gps).
* WebSocket ``ws://host:port/kiwi/<timestamp>/SND`` carries the audio channel (current firmware; older
  firmware used ``/<timestamp>/SND``, tried when the first path is refused or stays silent). Every server frame starts with a
  3-byte tag: ``MSG`` (text ``key=value`` pairs) or ``SND`` (flags u8, sequence u32 LE, S-meter u16 BE,
  then 16-bit big-endian PCM because we ask for ``compression=0``).
* The client sends text commands: ``SET auth``, ``SET AR OK``, ``SET mod ... freq``, ``SET agc``,
  ``SET keepalive`` (every few seconds, or the receiver drops the connection).
* Real spectrum (v0.0.5): a second WebSocket ``.../W/F`` on the same path prefix. The receiver computes the
  FFT itself and sends ``W/F`` frames: one pad byte, then ``<3I`` (x_bin, flags<<16|zoom, sequence) and
  ``wf_fft_size`` (1024) unsigned bytes, each ``dBm = byte - 255 + wf_cal``. ``SET zoom=Z cf=kHz`` picks the
  span (bandwidth / 2**Z) around a centre; x_bin counts bins of the deepest zoom, so
  ``start_hz = x_bin * bandwidth / (fft_size * 2**zoom_max)``. ``SET wf_comp=0`` asks for uncompressed rows.
  The spectrum channel is optional and separate: if the receiver refuses it (no free waterfall channel,
  older firmware), audio keeps playing and the analyser says why it shows demo data.

Rules kept here: one address, one connection attempt, no retries in a loop, no discovery or scanning of other
receivers, the receiver's user limit is respected (a full receiver is not connected to)."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import re
import struct
import time
import urllib.error
import urllib.request
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Any

from core.contracts import AudioSink, BackendError, ReceiverBackend
from core.i18n import _
from core.models import ReceiverInfo, ReceiverState, ReceiverStatus, SpectrumFrame
from core.version import APP_NAME, VERSION

log = logging.getLogger(__name__)

DEFAULT_PORT = 8073
KEEPALIVE_S = 5.0
OPEN_TIMEOUT_S = 8.0
FIRST_MSG_TIMEOUT_S = 5.0          # a receiver answers auth at once; silence means "wrong path"
STATUS_TIMEOUT_S = 6.0
FIRST_AUDIO_TIMEOUT_S = 12.0
WF_ZOOM = 7                        # 30 MHz / 2**7 ≈ 234 kHz around the tuned frequency
WF_MAX_FPS = 12.0                  # frames handed to the GUI per second at most
WF_SETUP_TIMEOUT_S = 8.0

# mode -> (kiwi mode, low cut Hz, high cut Hz)
KIWI_MODES: dict[str, tuple[str, int, int]] = {
    "AM": ("am", -4900, 4900),
    "AMN": ("amn", -2500, 2500),
    "USB": ("usb", 300, 2700),
    "LSB": ("lsb", -2700, -300),
    "CW": ("cw", 300, 700),
    "FM": ("nbfm", -6000, 6000),
}

_HOST = re.compile(r"^(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}"
                   r"[A-Za-z0-9])?)*$")


def parse_address(text: str) -> tuple[str, int]:
    """'host', 'host:port', 'http://host:port/...' -> (host, port). Raises ValueError with a message."""
    t = text.strip()
    if not t:
        raise ValueError(_("Enter the receiver address, e.g. myradio.example.org:8073"))
    t = re.sub(r"^(?:https?|wss?)://", "", t, flags=re.I)
    t = t.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if "@" in t:
        raise ValueError(_("The address must not contain a user name or password"))
    host, port = t, DEFAULT_PORT
    if t.startswith("["):                                   # [IPv6]:port
        end = t.find("]")
        if end < 0:
            raise ValueError(_("Invalid address"))
        host, rest = t[1:end], t[end + 1:]
        if rest.startswith(":"):
            port = _port(rest[1:])
        if not re.fullmatch(r"[0-9A-Fa-f:.]+", host):
            raise ValueError(_("Invalid address"))
        return host, port
    if t.count(":") == 1:
        host, p = t.split(":")
        port = _port(p)
    if not host or not _HOST.match(host) or len(host) > 253:
        raise ValueError(_("Invalid address"))
    return host.lower(), port


def _port(p: str) -> int:
    if not p.isdigit() or not 0 < int(p) < 65536:
        raise ValueError(_("Invalid port"))
    return int(p)


def format_address(host: str, port: int) -> str:
    h = f"[{host}]" if ":" in host else host
    return f"{h}:{port}"


def parse_status(text: str) -> ReceiverInfo:
    kv: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            kv[k.strip()] = v.strip()
    if not kv:
        raise BackendError(_("The address did not answer like a KiwiSDR receiver"))

    def num(key: str, default: int = 0) -> int:
        try:
            return int(float(kv.get(key, default)))
        except ValueError:
            return default
    lo, hi = 0.0, 30_000_000.0
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", kv.get("bands", ""))
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
    lat = lon = None
    g = re.match(r"\s*\(?\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)", kv.get("gps", ""))
    if g:
        lat, lon = float(g.group(1)), float(g.group(2))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
            lat = lon = None
    users, users_max = num("users"), num("users_max")
    offline = kv.get("offline", "no").lower() == "yes" or kv.get("status", "active") not in ("active", "")
    return ReceiverInfo(name=_clean(kv.get("name", "")), location=_clean(kv.get("loc", "")), users=users,
                        users_max=users_max, min_hz=lo, max_hz=hi, lat=lat, lon=lon,
                        antenna=_clean(kv.get("antenna", "")), version=_clean(kv.get("sw_version", "")),
                        available=not offline and not (users_max and users >= users_max))


def _clean(s: str, limit: int = 120) -> str:
    """Receiver-provided text: drop control characters and URL escapes, keep it short."""
    try:
        s = urllib.request.unquote(s)
    except Exception:
        pass
    s = "".join(ch for ch in s if ch.isprintable())
    return s[:limit]


def parse_msg(body: bytes) -> dict[str, str]:
    text = body.decode("utf-8", "replace").strip()
    out: dict[str, str] = {}
    for part in text.split(" "):
        if not part:
            continue
        k, _sep, v = part.partition("=")
        out[k] = v
    return out


def decode_snd(body: bytes) -> tuple[int, int, float, bytes]:
    """SND payload (after the tag) -> (flags, sequence, rssi dBm, PCM S16BE)."""
    if len(body) < 7:
        raise ValueError("short SND frame")
    flags, seq = struct.unpack("<BI", body[0:5])
    (smeter,) = struct.unpack(">H", body[5:7])
    return flags, seq, 0.1 * smeter - 127.0, body[7:]


SND_FLAG_COMPRESSED = 0x10


def decode_wf(body: bytes) -> tuple[int, int, int, bytes]:
    """W/F payload (after the 3-byte tag) -> (x_bin, zoom, sequence, bins)."""
    if len(body) < 1 + 12 + 16:
        raise ValueError("short W/F frame")
    x_bin, flags_zoom, seq = struct.unpack_from("<3I", body, 1)
    return x_bin, flags_zoom & 0xFFFF, seq, body[13:]


def wf_frame(x_bin: int, zoom: int, data: bytes, *, bandwidth_hz: float = 30_000_000.0, fft_size: int = 1024,
             zoom_max: int = 14, cal_db: float = 0.0, marker_hz: float = 0.0) -> SpectrumFrame:
    """Turn one W/F row into a SpectrumFrame (real data: synthetic=False)."""
    span = bandwidth_hz / (2 ** zoom)
    start = x_bin * bandwidth_hz / (fft_size * 2 ** zoom_max)
    bins = tuple(float(b) - 255.0 + cal_db for b in data)
    return SpectrumFrame(start, start + span, bins, marker_hz, synthetic=False, peak_db=max(bins))


class ProbeError(BackendError):
    """Status check failed. ``reachable`` is True when the host answered but not with a usable status page
    (older firmware): the audio connection may still work."""

    def __init__(self, message: str, reachable: bool) -> None:
        super().__init__(message)
        self.reachable = reachable


def fetch_status_sync(host: str, port: int, timeout: float = STATUS_TIMEOUT_S) -> str:
    url = f"http://{format_address(host, port)}/status"
    req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME.replace(' ', '')}/{VERSION}"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:      # noqa: S310 (user-entered http host)
        return resp.read(16_384).decode("utf-8", "replace")


StatusFetcher = Callable[[str, int], Awaitable[str]]
Connector = Callable[[str], Any]          # returns an async context manager / awaitable websocket


async def _default_fetch(host: str, port: int) -> str:
    return await asyncio.to_thread(fetch_status_sync, host, port)


def _default_connect(uri: str):
    from websockets.asyncio.client import connect
    return connect(uri, open_timeout=OPEN_TIMEOUT_S, ping_interval=None, compression=None, max_size=2 ** 20,
                   user_agent_header=f"{APP_NAME.replace(' ', '')}/{VERSION}")


class KiwiSDRReceiver(ReceiverBackend):
    def __init__(self, on_state: Callable[[ReceiverState], None], sink: AudioSink, *,
                 fetch_status: StatusFetcher | None = None, connect: Connector | None = None,
                 keepalive_s: float = KEEPALIVE_S, first_audio_timeout_s: float = FIRST_AUDIO_TIMEOUT_S,
                 first_msg_timeout_s: float = FIRST_MSG_TIMEOUT_S,
                 ident: str = "Linux Waves",
                 on_spectrum: Callable[[SpectrumFrame | None, str], None] | None = None,
                 wf_max_fps: float = WF_MAX_FPS) -> None:
        self._on_state = on_state
        self._sink = sink
        self._fetch = fetch_status or _default_fetch
        self._connect = connect or _default_connect
        self._keepalive_s = keepalive_s
        self._first_audio_timeout_s = first_audio_timeout_s
        self._first_msg_timeout_s = first_msg_timeout_s
        self._ident = re.sub(r"[^A-Za-z0-9_.-]", "_", ident)[:32]
        self._ws: Any = None
        self._tasks: list[asyncio.Task] = []
        self._closing = False
        self._sink_started = False
        self._last_rssi_pub = 0.0
        self.state = ReceiverState()
        self.sent: list[str] = []            # commands sent (kept short; used by tests and the log)
        self.packets = 0
        self.ws_path = ""                     # WebSocket path that answered
        self._gen = 0                         # bumped by open()/close(): a stale open() gives up
        # real spectrum (W/F channel); off when nobody listens
        self._on_spectrum = on_spectrum
        self.spectrum_enabled = on_spectrum is not None
        self.wf_zoom = WF_ZOOM
        self._wf_min_dt = 1.0 / wf_max_fps if wf_max_fps > 0 else 0.0
        self._wf_ws: Any = None
        self._wf_task: asyncio.Task | None = None
        self._wf_info: dict[str, str] = {}
        self._wf_last = 0.0
        self._wf_centred_khz = 0.0
        self.wf_frames = 0                    # rows received (tests, debug)
        self.spectrum_message = ""            # why there is no real spectrum, "" when it works

    # ---------------------------------------------------------------- state
    def _set(self, **changes: Any) -> None:
        self.state = replace(self.state, **changes)
        try:
            self._on_state(self.state)
        except Exception:
            log.exception("receiver state callback failed")

    # ---------------------------------------------------------------- contract
    async def probe(self, address: str) -> ReceiverInfo:
        host, port = parse_address(address)
        try:
            text = await asyncio.wait_for(self._fetch(host, port), STATUS_TIMEOUT_S + 1)
        except (asyncio.TimeoutError, TimeoutError) as exc:
            raise ProbeError(_("The receiver did not answer (time-out)"), reachable=False) from exc
        except urllib.error.HTTPError as exc:
            exc.close()
            raise ProbeError(_("The receiver answered with HTTP error {code}").format(code=exc.code),
                             reachable=True) from exc
        except (urllib.error.URLError, OSError) as exc:
            raise ProbeError(_("Cannot reach the receiver: {reason}").format(
                reason=getattr(exc, "reason", exc)), reachable=False) from exc
        try:
            return parse_status(text)
        except BackendError as exc:
            raise ProbeError(str(exc), reachable=True) from exc

    async def open(self, address: str, frequency_khz: float, mode: str) -> None:
        if self._ws is not None or self._tasks:
            await self.close()
        self._gen += 1
        gen = self._gen
        self._closing = False
        try:
            host, port = parse_address(address)
        except ValueError as exc:
            self._set(status=ReceiverStatus.ERROR, address=address, message=str(exc))
            return
        addr = format_address(host, port)
        self.packets = 0
        self.sent.clear()
        self._set(status=ReceiverStatus.CHECKING, address=addr, message=_("Checking the receiver…"),
                  frequency_khz=frequency_khz, mode=mode, rssi_dbm=None, info=None, sample_rate=0.0)
        info: ReceiverInfo | None = None
        try:
            info = await self.probe(addr)
        except ProbeError as exc:
            log.info("status check failed for %s: %s", addr, exc)
            if gen != self._gen:
                return
            if not exc.reachable:
                self._set(status=ReceiverStatus.ERROR, message=str(exc))
                return
            # reachable but no usable /status (older firmware): the audio connection decides
        if gen != self._gen:                      # closed or replaced while checking
            return
        if info is not None:
            if info.full:
                self._set(status=ReceiverStatus.BUSY, info=info,
                          message=_("All {n} channels of this receiver are in use. Try again later.").format(
                              n=info.users_max))
                return
            if not info.available:
                self._set(status=ReceiverStatus.ERROR, info=info, message=_("The receiver is offline"))
                return
            if not info.min_hz <= frequency_khz * 1000 <= info.max_hz:
                frequency_khz = min(max(frequency_khz, info.min_hz / 1000), info.max_hz / 1000)
        self._set(status=ReceiverStatus.CONNECTING, info=info, frequency_khz=frequency_khz,
                  message=_("Connecting…"))
        ts = int(time.time())
        first: bytes | str | None = None
        error: BaseException | None = None
        ws = None
        for path in (f"/kiwi/{ts}/SND", f"/{ts}/SND"):     # current firmware first, then the old path
            try:
                ws = await asyncio.wait_for(self._connect(f"ws://{addr}{path}"), OPEN_TIMEOUT_S + 1)
                await ws.send("SET auth t=kiwi p=#")
                first = await asyncio.wait_for(ws.recv(), self._first_msg_timeout_s)
                self.ws_path = path
                break
            except Exception as exc:                   # DNS, refused, handshake rejected, silent, closed
                error = exc
                log.info("kiwi %s: %r", path, exc)
                if ws is not None:
                    with contextlib.suppress(Exception):
                        await ws.close()
                ws = None
            if gen != self._gen:
                return
        if ws is not None and gen != self._gen:        # closed or replaced while connecting
            with contextlib.suppress(Exception):
                await ws.close()
            return
        self._ws = ws
        if ws is not None:
            self.sent.append("SET auth t=kiwi p=#")
        if self._ws is None:
            self._set(status=ReceiverStatus.ERROR, message=_("Cannot open the audio connection: {reason}").format(
                reason=_short(error) if error else "?"))
            return
        self._tasks = [asyncio.create_task(self._reader(first), name="kiwi-reader"),
                       asyncio.create_task(self._keepalive(), name="kiwi-keepalive"),
                       asyncio.create_task(self._watchdog(), name="kiwi-watchdog")]

    async def tune(self, frequency_khz: float, mode: str) -> None:
        if mode not in KIWI_MODES:
            raise ValueError(_("Unsupported mode {mode}").format(mode=mode))
        info = self.state.info
        lo, hi = (info.min_hz, info.max_hz) if info else (0.0, 30_000_000.0)
        if not lo <= frequency_khz * 1000 <= hi:
            raise ValueError(_("Frequency outside the receiver range ({lo:.0f}–{hi:.0f} kHz)").format(
                lo=lo / 1000, hi=hi / 1000))
        self._set(frequency_khz=frequency_khz, mode=mode)
        if (reset := getattr(self._sink, "reset_level", None)) is not None:
            reset()
        if self._ws is not None and self.state.sample_rate:
            await self._send_tune()
        await self._wf_centre()

    async def close(self) -> None:
        self._gen += 1
        self._closing = True
        await self._wf_stop("")
        current = asyncio.current_task()
        tasks, self._tasks = self._tasks, []
        for t in tasks:
            if t is not current:
                t.cancel()
        for t in tasks:
            if t is not current:
                try:
                    await t
                except (asyncio.CancelledError, Exception):
                    pass
        ws, self._ws = self._ws, None
        if ws is not None:
            try:
                await asyncio.wait_for(ws.close(), 3)
            except Exception:
                pass
        self._stop_sink()
        if self.state.status not in (ReceiverStatus.DISCONNECTED, ReceiverStatus.BUSY, ReceiverStatus.ERROR):
            self._set(status=ReceiverStatus.DISCONNECTED, message=_("Disconnected"), rssi_dbm=None)

    # ---------------------------------------------------------------- internals
    async def _send(self, text: str) -> None:
        if self._ws is None:
            return
        await self._ws.send(text)
        if not text.startswith("SET keepalive"):
            self.sent.append(text)
            del self.sent[:-50]

    async def _send_tune(self) -> None:
        kmode, lc, hc = KIWI_MODES.get(self.state.mode, KIWI_MODES["AM"])
        await self._send(f"SET mod={kmode} low_cut={lc} high_cut={hc} freq={self.state.frequency_khz:.3f}")

    async def _setup(self) -> None:
        await self._send("SET compression=0")
        await self._send(f"SET ident_user={self._ident}")
        await self._send("SET agc=1 hang=0 thresh=-100 slope=6 decay=1000 manGain=50")
        await self._send("SET squelch=0 max=0")
        await self._send_tune()
        if self.spectrum_enabled and self._wf_task is None:
            self._wf_task = asyncio.create_task(self._wf_run(self._gen), name="kiwi-waterfall")

    def _stop_sink(self) -> None:
        if self._sink_started:
            self._sink_started = False
            try:
                self._sink.stop()
            except Exception:
                log.exception("audio sink stop failed")

    async def _fail(self, message: str, status: ReceiverStatus = ReceiverStatus.ERROR) -> None:
        if self._closing:
            return
        self._set(status=status, message=message, rssi_dbm=None)
        await self.close()

    async def _reader(self, first: bytes | str | None = None) -> None:
        ws = self._ws
        try:
            if first is not None and await self._on_frame(first):
                return
            async for frame in ws:
                if await self._on_frame(frame):
                    return
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not self._closing:
                log.info("kiwi connection error: %r", exc)
                await self._fail(_("Connection lost: {reason}").format(reason=_short(exc)))
            return
        if not self._closing:
            code = getattr(ws, "close_code", None)
            reason = getattr(ws, "close_reason", "") or ""
            log.info("kiwi closed by server: %s %s", code, reason)
            await self._fail(_("The receiver closed the connection (time limit or kicked)"),
                             status=ReceiverStatus.DISCONNECTED)

    async def _on_frame(self, frame: bytes | str) -> bool:
        if isinstance(frame, str):
            frame = frame.encode("utf-8", "replace")
        tag, body = frame[:3], frame[3:]
        if tag == b"MSG":
            return await self._on_msg(parse_msg(body))
        if tag == b"SND":
            self._on_snd(body)
        return False

    async def _on_msg(self, msg: dict[str, str]) -> bool:
        """Handle a MSG frame. Returns True when the connection is over."""
        if "too_busy" in msg:
            n = msg.get("too_busy") or ""
            if n in ("", "0"):         # sent also when the receiver's time limit per address is used up
                text = _("The receiver ended the session (no free channel or its time limit per user is "
                         "reached). Try again later or choose another receiver.")
            else:
                text = _("All {n} channels of this receiver are in use. Try again later.").format(n=n)
            await self._fail(text, status=ReceiverStatus.BUSY)
            return True
        if msg.get("badp") == "1":
            await self._fail(_("This receiver needs a password (not supported yet)"))
            return True
        if "down" in msg:
            await self._fail(_("The receiver is down for maintenance"))
            return True
        if "redirect" in msg:
            await self._fail(_("The receiver redirects to another address; enter that address instead"))
            return True
        if "audio_rate" in msg:
            try:
                await self._send(f"SET AR OK in={int(float(msg['audio_rate']))} out=44100")
            except ValueError:
                pass
        if "sample_rate" in msg:
            try:
                rate = float(msg["sample_rate"])
            except ValueError:
                return False
            if not 4000 <= rate <= 50_000:
                await self._fail(_("Unexpected audio rate from the receiver"))
                return True
            self._set(sample_rate=rate)
            if not self._sink_started:
                try:
                    self._sink.start(round(rate), "S16BE")
                    self._sink_started = True
                except Exception as exc:
                    await self._fail(_("Audio output failed: {reason}").format(reason=_short(exc)))
                    return True
            await self._setup()
        return False

    def _on_snd(self, body: bytes) -> None:
        try:
            flags, _seq, rssi, pcm = decode_snd(body)
        except (ValueError, struct.error):
            return
        if flags & SND_FLAG_COMPRESSED:
            return            # we ask for compression=0; ignore stray compressed frames
        self.packets += 1
        if self.state.status is not ReceiverStatus.CONNECTED:
            self._set(status=ReceiverStatus.CONNECTED, message=_("Receiving"), rssi_dbm=rssi)
        if (observe := getattr(self._sink, "observe", None)) is not None:
            observe(rssi)
        if self._sink_started and pcm:
            try:
                self._sink.write(pcm if len(pcm) % 2 == 0 else pcm[:-1])
            except Exception:
                log.exception("audio sink write failed")
        now = time.monotonic()
        if now - self._last_rssi_pub >= 0.2:
            self._last_rssi_pub = now
            self._set(rssi_dbm=rssi)

    # ---------------------------------------------------------------- real spectrum (W/F channel)
    async def set_spectrum(self, enabled: bool) -> None:
        """Switch the analyser's real data on or off while connected (one new W/F connection at most)."""
        self.spectrum_enabled = enabled and self._on_spectrum is not None
        if not self.spectrum_enabled:
            await self._wf_stop(_("Analyser switched off"))
        elif self._wf_task is None and self._ws is not None and self.state.sample_rate:
            self._wf_task = asyncio.create_task(self._wf_run(self._gen), name="kiwi-waterfall")

    def _wf_publish(self, frame: SpectrumFrame | None, message: str = "") -> None:
        self.spectrum_message = message
        if self._on_spectrum is None:
            return
        try:
            self._on_spectrum(frame, message)
        except Exception:
            log.exception("spectrum callback failed")

    async def _wf_stop(self, message: str) -> None:
        task, self._wf_task = self._wf_task, None
        if task is not None and task is not asyncio.current_task():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
        ws, self._wf_ws = self._wf_ws, None
        if ws is not None:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(ws.close(), 3)
        if task is not None or ws is not None:
            self._wf_publish(None, message)

    async def _wf_send(self, text: str) -> None:
        if self._wf_ws is not None:
            await self._wf_ws.send(text)
            if not text.startswith("SET keepalive"):
                self.sent.append("W/F " + text)
                del self.sent[:-50]

    async def _wf_centre(self) -> None:
        if self._wf_ws is None or "wf_setup" not in self._wf_info:
            return
        khz = self.state.frequency_khz
        if abs(khz - self._wf_centred_khz) < 0.001:
            return
        self._wf_centred_khz = khz
        with contextlib.suppress(Exception):
            await self._wf_send(f"SET zoom={self.wf_zoom} cf={khz:.3f}")

    async def _wf_run(self, gen: int) -> None:
        """One W/F connection for the life of the audio connection. Failures end it with a message;
        it is never retried in a loop and never touches the audio channel."""
        addr = self.state.address
        path = (self.ws_path or "/kiwi/0/SND").rsplit("/", 1)[0] + "/W/F"
        self._wf_info = {}
        self._wf_centred_khz = 0.0
        self.wf_frames = 0
        try:
            ws = await asyncio.wait_for(self._connect(f"ws://{addr}{path}"), OPEN_TIMEOUT_S + 1)
        except Exception as exc:
            log.info("kiwi W/F connect: %r", exc)
            self._wf_task = None
            self._wf_publish(None, _("This receiver did not open its spectrum channel ({reason}).").format(
                reason=_short(exc)))
            return
        if gen != self._gen:
            with contextlib.suppress(Exception):
                await ws.close()
            return
        self._wf_ws = ws
        message = _("The receiver closed its spectrum channel.")
        try:
            await self._wf_send("SET auth t=kiwi p=#")
            last_ka = time.monotonic()
            deadline = time.monotonic() + WF_SETUP_TIMEOUT_S
            while True:
                try:
                    frame = await asyncio.wait_for(ws.recv(), max(0.5, self._keepalive_s))
                except (asyncio.TimeoutError, TimeoutError):
                    frame = None
                now = time.monotonic()
                if now - last_ka >= self._keepalive_s:
                    last_ka = now
                    await self._wf_send("SET keepalive")
                if frame is None:
                    if "wf_setup" not in self._wf_info and now > deadline:
                        message = _("This receiver sends no spectrum (older firmware?).")
                        return
                    continue
                if isinstance(frame, str):
                    frame = frame.encode("utf-8", "replace")
                tag, body = frame[:3], frame[3:]
                if tag == b"MSG":
                    msg = parse_msg(body)
                    if "too_busy" in msg:
                        message = _("No free spectrum channel on this receiver; audio keeps playing.")
                        return
                    if msg.get("badp") == "1":
                        message = _("The spectrum channel needs a password.")
                        return
                    self._wf_info.update(msg)
                    if "wf_setup" in msg:
                        await self._wf_send(f"SET zoom={self.wf_zoom} cf={self.state.frequency_khz:.3f}")
                        self._wf_centred_khz = self.state.frequency_khz
                        await self._wf_send("SET maxdb=0 mindb=-130")
                        await self._wf_send("SET wf_speed=4")
                        await self._wf_send("SET wf_comp=0")
                elif tag == b"W/F" and "wf_setup" in self._wf_info:
                    self._on_wf(body, now)
        except asyncio.CancelledError:
            message = ""
            raise
        except Exception as exc:
            log.info("kiwi W/F: %r", exc)
            message = _("Spectrum connection lost: {reason}").format(reason=_short(exc))
        finally:
            if self._wf_ws is ws:
                self._wf_ws = None
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(ws.close(), 3)
            if self._wf_task is asyncio.current_task():
                self._wf_task = None
            if message:
                self._wf_publish(None, message)

    def _on_wf(self, body: bytes, now: float) -> None:
        try:
            x_bin, zoom, _seq, data = decode_wf(body)
        except (ValueError, struct.error):
            return
        if self._wf_min_dt and now - self._wf_last < self._wf_min_dt:
            return                       # the GUI gets at most WF_MAX_FPS rows per second
        self._wf_last = now

        def num(key: str, default: float) -> float:
            try:
                return float(self._wf_info.get(key, default))
            except ValueError:
                return default
        fft = int(num("wf_fft_size", 0))
        if fft and len(data) != fft:
            return                       # e.g. a compressed row before "wf_comp=0" took effect: not dB values
        frame = wf_frame(x_bin, zoom, data, bandwidth_hz=num("bandwidth", 30e6),
                         fft_size=int(num("wf_fft_size", len(data) or 1024)), zoom_max=int(num("zoom_max", 14)),
                         cal_db=num("wf_cal", 0.0), marker_hz=self.state.frequency_khz * 1000)
        self.wf_frames += 1
        self._wf_publish(frame, "")

    async def _keepalive(self) -> None:
        while True:
            await asyncio.sleep(self._keepalive_s)
            try:
                await self._send("SET keepalive")
            except Exception:
                return

    async def _watchdog(self) -> None:
        await asyncio.sleep(self._first_audio_timeout_s)
        if self.packets == 0 and not self._closing:
            await self._fail(_("No audio from the receiver"))


def _short(exc: BaseException) -> str:
    text = str(exc) or type(exc).__name__
    return text.splitlines()[0][:140]
