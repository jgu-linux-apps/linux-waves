"""Real FRN (Free Radio Network) session: glue between the FRN client (modules.world_ptt.frn), the GSM codec
and GStreamer (modules.audio), the app's channel list and radio state. A sibling of app/ptt_live.py, kept
separate from Mumble on purpose.

Threads: the FRN client and the playback clock run on the AsyncRunner's asyncio thread; the microphone
delivers 20 ms frames on a GStreamer thread and they reach the client through call_soon_threadsafe, in
order; GTK is touched only through `dispatch` and the event bus.

Safety: the microphone opens only on the PTT press, the client asks the server for the floor (TX0) and
sends voice only after DO_TX, and release, focus loss, disconnect or a dropped connection close the
microphone and give the floor back."""
from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import logging
from collections import deque
from collections.abc import Callable
from typing import Any

from core.events import EventBus, Topic
from core.models import Channel, ChannelKind, PttLink, PttState, User, UserStatus, VoiceServer
from modules.audio import gsm
from modules.audio.mixer import VoiceMixer
from modules.audio.opus import FRAME_BYTES
from modules.world_ptt import frn_proto as fp
from modules.world_ptt.frn import FrnClient, FrnError

log = logging.getLogger(__name__)

TICK_S = 0.020
SPEAKER_TIMEOUT_S = 1.0           # no voice packet for this long: the speaker released PTT
MAX_PENDING_PACKETS = 5           # audio kept while waiting for the floor (1 s); older is dropped
PREBUFFER_FRAMES = 12             # 240 ms before a speaker is heard (FRN packets are 200 ms)
MAX_QUEUE_FRAMES = 60

COUNTRY_CODES = {"poland": "PL", "polska": "PL", "germany": "DE", "deutschland": "DE", "czech republic": "CZ",
                 "czechia": "CZ", "slovakia": "SK", "ukraine": "UA", "lithuania": "LT", "great britain": "GB",
                 "united kingdom": "GB", "england": "GB", "netherlands": "NL", "belgium": "BE", "spain": "ES",
                 "italy": "IT", "france": "FR", "austria": "AT", "switzerland": "CH", "portugal": "PT",
                 "greece": "GR", "hungary": "HU", "slovenia": "SI", "denmark": "DK", "brazil": "BR"}


def frn_channel_key(host: str, port: int, net: str) -> str:
    return f"frn:{host}:{port}/{net}"


class LiveFRN:
    """One FRN connection at a time, with microphone, GSM codec and playback around it."""

    def __init__(self, bus: EventBus, dispatch: Callable[[Callable[[], None]], None], *,
                 on_roster: Callable[[list[Channel], list[User], str | None], None],
                 on_remote_talk: Callable[[bool], None],
                 mic_factory: Callable[..., Any] | None = None, playback: Any = None,
                 client_factory: Callable[..., FrnClient] = FrnClient) -> None:
        self._bus = bus
        self._dispatch = dispatch
        self._on_roster = on_roster
        self._on_remote_talk = on_remote_talk
        self._client = client_factory(self._on_client_event)
        self._mic_factory = mic_factory
        self._mic = None
        self._playback = playback
        self._loop: asyncio.AbstractEventLoop | None = None
        self._encoder: gsm.GsmEncoder | None = None
        self._decoders: dict[int, gsm.GsmDecoder] = {}
        self._upsamplers: dict[int, gsm.Upsampler] = {}
        self._last_voice: dict[int, float] = {}
        self._mixer = VoiceMixer(FRAME_BYTES, prebuffer=PREBUFFER_FRAMES, max_queue=MAX_QUEUE_FRAMES)
        self._clock: asyncio.Task | None = None
        self._pcm8 = bytearray()                  # microphone audio at 8 kHz not yet encoded
        self._pending: deque[bytes] = deque()     # encoded packets waiting for the floor
        self._tx_open = False                     # between PTT press and release (GStreamer thread reads it)
        self._talking: set[int] = set()
        self._logged_count = -1                   # diagnostics: last people count written to the log
        self._voice_packets = 0                   # diagnostics: voice packets received in this session
        self._server: VoiceServer | None = None
        self.state = PttState()
        self.noise_suppression = True
        self.echo_cancel = True
        self.mic_gain = 1.0
        self.tx_error = ""

    # ------------------------------------------------------------------ state
    @property
    def client(self) -> FrnClient:
        return self._client

    @property
    def connected(self) -> bool:
        return self.state.link is PttLink.CONNECTED

    @property
    def server(self) -> VoiceServer | None:
        return self._server

    def _set_state(self, **changes: Any) -> None:
        self.state = dataclasses.replace(self.state, **changes)
        self._bus.publish(Topic.PTT_STATE, self.state)

    def current_channel_key(self) -> str | None:
        if not self.connected or self._server is None:
            return None
        return frn_channel_key(self._server.host, self._server.port, self._server.net)

    # ------------------------------------------------------------------ connect / disconnect
    async def connect(self, server: VoiceServer, account: fp.FrnAccount) -> fp.LoginReply:
        await self.disconnect(publish=False)
        self._loop = asyncio.get_running_loop()
        self._server = server
        self._set_state(link=PttLink.CONNECTING, server=server, username=account.on, error="",
                        channel=server.net, users_online=0, self_signed=False, welcome="", talking=())
        try:
            reply = await self._client.connect(server.host, server.port, account, server.net)
        except FrnError as exc:
            self._set_state(link=PttLink.ERROR, error=f"frn_{exc.code}")
            raise
        except asyncio.CancelledError:
            self._set_state(link=PttLink.DEMO, error="")
            raise
        self._start_audio()
        self._clock = asyncio.create_task(self._run_clock())
        from modules.world_ptt.mumble import strip_html
        self._set_state(link=PttLink.CONNECTED, welcome=strip_html(reply.info, 400))
        self._publish_roster()
        return reply

    async def disconnect(self, publish: bool = True) -> None:
        self.stop_transmit()
        clock, self._clock = self._clock, None
        if clock is not None:
            clock.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await clock
        await self._client.disconnect()
        self._stop_audio()
        if publish and self.state.link is not PttLink.DEMO:
            self._set_state(link=PttLink.DEMO, error="", channel="", users_online=0, talking=())
            self._dispatch(lambda: self._on_remote_talk(False))

    def _start_audio(self) -> None:
        self._mixer.clear()
        self._decoders.clear()
        self._upsamplers.clear()
        self._last_voice.clear()
        self._talking = set()
        self._logged_count = -1
        self._voice_packets = 0
        if self._playback is not None:
            try:
                self._playback.start(48000, "S16LE")
            except Exception as exc:          # no audio device: talking still works, listening does not
                log.warning("voice playback unavailable: %s", exc)

    def _stop_audio(self) -> None:
        if self._logged_count >= 0:          # once per session that reached the roster
            log.info("FRN: session ended, %d voice packets received (%.0f s of speech)",
                     self._voice_packets, self._voice_packets * 0.2)
            self._logged_count = -1
        if self._playback is not None:
            with contextlib.suppress(Exception):
                self._playback.stop()
        for d in self._decoders.values():
            d.close()
        self._decoders.clear()
        self._upsamplers.clear()
        self._mixer.clear()
        self._talking = set()

    async def join(self, _channel_id: int) -> None:      # one net per FRN connection: nothing to join
        return None

    # ------------------------------------------------------------------ incoming
    def _on_client_event(self, kind: str, data: object) -> None:      # asyncio thread
        if kind == "voice":
            index, packet = data                                       # type: ignore[misc]
            self._on_voice(index, packet)
        elif kind == "clients":
            self._publish_roster()
        elif kind == "tx_granted":
            log.info("FRN: the server gave the floor, sending voice")
            self._flush_pending()
        elif kind == "tx_denied":
            log.info("FRN: the server did not give the floor")
            self._pending.clear()
            self.tx_error = "frn_no_floor"
            self._bus.publish(Topic.PTT_NOTICE, "frn_no_floor")
        elif kind == "list":
            name, lines = data                                         # type: ignore[misc]
            if name == "text":
                log.info("FRN text message (%d lines)", len(lines))
        elif kind == "closed":
            if data is not None:
                log.info("FRN connection ended: %s", data)
                self._stop_after_drop(data)                            # type: ignore[arg-type]

    def _stop_after_drop(self, err: FrnError) -> None:
        self._close_mic()
        if self._clock is not None:
            self._clock.cancel()
            self._clock = None
        self._stop_audio()
        self._set_state(link=PttLink.ERROR, error=f"frn_{err.code}", talking=())
        self._dispatch(lambda: self._on_remote_talk(False))
        self._dispatch(lambda: self._bus.publish(Topic.PTT_NOTICE, "frn_dropped"))

    def _on_voice(self, index: int, packet: bytes) -> None:
        self._voice_packets += 1
        if self._voice_packets == 1:
            log.info("FRN: first voice received in this session")
        dec = self._decoders.get(index)
        if dec is None:
            try:
                dec = self._decoders[index] = gsm.GsmDecoder()
            except gsm.GsmError as exc:
                log.warning("GSM decoder: %s", exc)
                return
            self._upsamplers[index] = gsm.Upsampler()
        try:
            pcm = self._upsamplers[index].process(dec.decode(packet))
        except (gsm.GsmError, ValueError):
            return
        self._mixer.push(index, pcm)
        assert self._loop is not None
        self._last_voice[index] = self._loop.time()

    def _publish_roster(self) -> None:
        srv = self._server
        if srv is None:
            return
        clients = self._client.clients
        if len(clients) != self._logged_count:
            self._logged_count = len(clients)
            log.info("FRN: %d people in the net", len(clients))     # a count only, no names
        users = []
        for c in clients[:200]:
            status = UserStatus.TX if c.index in self._talking else UserStatus.IDLE
            users.append(User(callsign=c.name or "?", country=COUNTRY_CODES.get(c.country.strip().lower(), ""),
                              status=status))
        key = frn_channel_key(srv.host, srv.port, srv.net)
        channels = [Channel(key, srv.net or srv.title, ChannelKind.PUBLIC, len(clients),
                            "FRN · " + srv.host)]
        names = tuple(c.name for c in clients if c.index in self._talking)
        self._set_state(channel=srv.net, users_online=len(clients), talking=names)
        self._dispatch(lambda: self._on_roster(channels, users, key))

    async def _run_clock(self) -> None:
        """Every 20 ms: one mixed frame to the speakers; every 100 ms: who is talking."""
        loop = asyncio.get_running_loop()
        next_t = loop.time()
        n = 0
        while True:
            next_t += TICK_S
            delay = next_t - loop.time()
            if delay < -0.2:
                next_t = loop.time()
            elif delay > 0:
                await asyncio.sleep(delay)
            frame = self._mixer.tick()
            if frame is not None and self._playback is not None:
                self._playback.write(frame)
            n += 1
            if n % 5 == 0:
                self._check_talking(loop.time())

    def _check_talking(self, now: float) -> None:
        for idx, t in list(self._last_voice.items()):
            if now - t > SPEAKER_TIMEOUT_S:
                del self._last_voice[idx]
                self._mixer.end(idx)
        talking = set(self._last_voice) | self._mixer.active()
        if talking != self._talking:
            was = bool(self._talking)
            self._talking = talking
            self._publish_roster()
            if bool(talking) != was:
                active = bool(talking)
                self._dispatch(lambda: self._on_remote_talk(active))

    # ------------------------------------------------------------------ outgoing (PTT)
    def start_transmit(self) -> bool:
        """Main thread, on the PTT press: open the microphone and ask the server for the floor."""
        self.tx_error = ""
        if not self.connected or self._mic_factory is None or self._loop is None:
            self.tx_error = "not_connected" if not self.connected else "no_microphone"
            return False
        try:
            if self._encoder is None:
                self._encoder = gsm.GsmEncoder()
        except gsm.GsmError as exc:
            self.tx_error = "no_gsm"
            log.warning("GSM encoder: %s", exc)
            return False
        if self._mic is None:
            self._mic = self._mic_factory(self._on_mic_frame, FRAME_BYTES)
        self._pcm8.clear()
        self._pending.clear()
        self._tx_open = True
        if not self._mic.start(noise_suppression=self.noise_suppression, echo_probe="", gain=self.mic_gain):
            self._tx_open = False
            self.tx_error = "no_microphone"
            return False
        self._loop.call_soon_threadsafe(self._client.request_transmit)
        return True

    def _on_mic_frame(self, pcm48: bytes) -> None:                    # GStreamer thread
        enc, loop = self._encoder, self._loop
        if not self._tx_open or enc is None or loop is None:
            return
        self._pcm8 += gsm.downsample_48k(pcm48)
        while len(self._pcm8) >= gsm.PACKET_PCM_BYTES:
            chunk = bytes(self._pcm8[:gsm.PACKET_PCM_BYTES])
            del self._pcm8[:gsm.PACKET_PCM_BYTES]
            try:
                packet = enc.encode(chunk)
            except (gsm.GsmError, ValueError) as exc:
                log.warning("GSM encode: %s", exc)
                continue
            loop.call_soon_threadsafe(self._queue_packet, packet)

    def _queue_packet(self, packet: bytes) -> None:                    # asyncio thread
        if self._client.transmitting:
            self._client.send_voice(packet)
        elif self._client.tx_state == "waiting":
            self._pending.append(packet)
            while len(self._pending) > MAX_PENDING_PACKETS:
                self._pending.popleft()

    def _flush_pending(self) -> None:
        while self._pending:
            self._client.send_voice(self._pending.popleft())

    def _close_mic(self) -> None:
        self._tx_open = False
        if self._mic is not None and self._mic.running:
            self._mic.stop()                  # waits for the streaming thread: no frame after this

    def stop_transmit(self) -> None:
        """PTT released, focus lost, time-out or disconnect. Always safe to call, from the main thread."""
        was_open = self._tx_open
        self._close_mic()
        loop, enc = self._loop, self._encoder
        if loop is None or loop.is_closed():
            return
        if was_open and enc is not None and self._pcm8:
            tail = bytes(self._pcm8) + bytes(gsm.PACKET_PCM_BYTES - len(self._pcm8))   # pad the last words
            self._pcm8.clear()
            with contextlib.suppress(gsm.GsmError, ValueError):
                loop.call_soon_threadsafe(self._queue_packet, enc.encode(tail))
        loop.call_soon_threadsafe(self._end_tx)

    def _end_tx(self) -> None:                                         # asyncio thread, after queued voice
        self._pending.clear()
        self._client.stop_transmit()

    def set_audio(self, *, noise_suppression: bool, echo_cancel: bool, mic_level: int) -> None:
        self.noise_suppression = noise_suppression
        self.echo_cancel = echo_cancel
        self.mic_gain = max(0.0, min(2.0, mic_level / 70.0))
