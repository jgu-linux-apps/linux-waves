"""Real WORLD PTT: glue between the Mumble client (modules.world_ptt), Opus and GStreamer (modules.audio)
and the app's channel list and radio state. Lives in app/ because it is the one place allowed to join
two modules.

Threads: the Mumble client and the mixer clock run on the AsyncRunner's asyncio thread; the microphone
delivers frames on a GStreamer thread; everything the UI sees goes through `dispatch` (GLib idle in the
app) and the event bus, so GTK is only touched on the main thread."""
from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import logging
import time
from collections.abc import Callable
from typing import Any

from core.events import EventBus, Topic
from core.models import Channel, ChannelKind, PttLink, PttState, User, UserStatus, VoiceServer
from modules.audio.mixer import VoiceMixer
from modules.audio.opus import FRAME_BYTES, OpusDecoder, OpusEncoder, OpusError
from modules.world_ptt import mumble_proto as mp
from modules.world_ptt.mumble import MumbleClient, MumbleError, ServerSession, strip_html

log = logging.getLogger(__name__)

TICK_S = 0.020
ROSTER_EVERY_TICKS = 5            # talking indicators refresh every 100 ms
ECHO_PROBE = "lwprobe"
MAX_USERS_SHOWN = 60


def channel_key(host: str, port: int, cid: int) -> str:
    return f"mumble:{host}:{port}/{cid}"


def parse_channel_key(key: str) -> tuple[str, int] | None:
    """-> (server address, channel id) for ids made by channel_key()."""
    if not key.startswith("mumble:") or "/" not in key:
        return None
    addr, _, cid = key[7:].rpartition("/")
    try:
        return addr, int(cid)
    except ValueError:
        return None


def build_channels(sess: ServerSession) -> list[Channel]:
    """Server tree -> flat list in tree order; sub-channels are marked with a leading dot per level."""
    children: dict[int | None, list[mp.ChannelInfo]] = {}
    for ch in sess.channels.values():
        parent = ch.parent if ch.parent in sess.channels and ch.parent != ch.id else None
        children.setdefault(parent, []).append(ch)
    counts: dict[int, int] = {}
    for u in sess.users.values():
        counts[u.channel_id] = counts.get(u.channel_id, 0) + 1
    out: list[Channel] = []

    def walk(parent: int | None, depth: int) -> None:
        for ch in sorted(children.get(parent, []), key=lambda c: (c.position, c.name.lower())):
            prefix = "· " * max(0, depth - 1)
            kind = ChannelKind.PUBLIC if ch.can_enter else ChannelKind.PRIVATE
            out.append(Channel(channel_key(sess.host, sess.port, ch.id), prefix + (ch.name or "—"), kind,
                               counts.get(ch.id, 0), strip_html(ch.description, 200)))
            if depth < 8:
                walk(ch.id, depth + 1)

    walk(None, 0)
    return out


def build_users(sess: ServerSession, talking: set[int], transmitting: bool) -> list[User]:
    here = [u for u in sess.users.values() if u.channel_id == sess.channel_id]
    here.sort(key=lambda u: (u.session != sess.session, u.name.lower()))
    out = []
    for u in here[:MAX_USERS_SHOWN]:
        if u.session == sess.session:
            status = UserStatus.TX if transmitting else UserStatus.IDLE
        else:
            status = UserStatus.TX if u.session in talking else UserStatus.IDLE
        out.append(User(callsign=u.name or "?", country="", status=status))
    return out


class LivePTT:
    """One Mumble connection at a time, with microphone, codec and playback around it."""

    def __init__(self, bus: EventBus, dispatch: Callable[[Callable[[], None]], None], *,
                 on_roster: Callable[[list[Channel], list[User], str | None], None],
                 on_remote_talk: Callable[[bool], None],
                 cert_lookup: Callable[[str], str | None], cert_save: Callable[[str, str], None],
                 mic_factory: Callable[..., Any] | None = None, playback: Any = None,
                 client_factory: Callable[..., MumbleClient] = MumbleClient) -> None:
        self._bus = bus
        self._dispatch = dispatch
        self._on_roster = on_roster
        self._on_remote_talk = on_remote_talk
        self._client = client_factory(self._on_client_event, cert_lookup=cert_lookup, cert_save=cert_save)
        self._mic_factory = mic_factory
        self._mic = None
        self._playback = playback
        self._encoder: OpusEncoder | None = None
        self._decoders: dict[int, OpusDecoder] = {}
        self._mixer = VoiceMixer(FRAME_BYTES)
        self._clock: asyncio.Task | None = None
        self._talking: set[int] = set()
        self._server: VoiceServer | None = None
        self.state = PttState()
        self.noise_suppression = True
        self.echo_cancel = True
        self.mic_gain = 1.0
        self.tx_error = ""

    # ------------------------------------------------------------------ state
    @property
    def client(self) -> MumbleClient:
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
        sess = self._client.session
        if sess is None:
            return None
        return channel_key(sess.host, sess.port, sess.channel_id)

    # ------------------------------------------------------------------ connect / disconnect
    async def connect(self, server: VoiceServer, username: str, password: str = "") -> ServerSession:
        await self.disconnect(publish=False)
        self._server = server
        self._set_state(link=PttLink.CONNECTING, server=server, username=username, error="", channel="",
                        users_online=0, self_signed=False, welcome="", talking=())
        try:
            sess = await self._client.connect(server.host, server.port, username, password)
        except MumbleError as exc:
            self._set_state(link=PttLink.ERROR, error=exc.code)
            raise
        except asyncio.CancelledError:
            self._set_state(link=PttLink.DEMO, error="")
            raise
        self._start_audio()
        self._clock = asyncio.create_task(self._run_clock())
        self._set_state(link=PttLink.CONNECTED, self_signed=sess.self_signed, welcome=sess.welcome)
        self._publish_roster(sess)
        return sess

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
        self._talking = set()
        if self._playback is not None:
            try:
                self._playback.start(48000, "S16LE")
            except Exception as exc:          # no audio device: talking still works, listening does not
                log.warning("voice playback unavailable: %s", exc)

    def _stop_audio(self) -> None:
        if self._playback is not None:
            with contextlib.suppress(Exception):
                self._playback.stop()
        for dec in self._decoders.values():
            dec.close()
        self._decoders.clear()
        self._mixer.clear()
        self._talking = set()

    async def join(self, channel_id: int) -> None:
        await self._client.join(channel_id)

    # ------------------------------------------------------------------ incoming
    def _on_client_event(self, kind: str, data: object) -> None:      # asyncio thread
        if kind == "voice":
            self._on_voice(data)                                       # type: ignore[arg-type]
        elif kind == "roster":
            self._publish_roster(data)                                 # type: ignore[arg-type]
        elif kind == "closed":
            err = data
            if err is None:
                return
            log.info("Mumble connection ended: %s", err)
            self._stop_after_drop(err)                                 # type: ignore[arg-type]
        elif kind == "text":
            name, text = data                                          # type: ignore[misc]
            log.info("Mumble text from %s: %s", name, text[:200])
        elif kind == "denied":
            self._set_state(error="denied")

    def _stop_after_drop(self, err: MumbleError) -> None:
        self.stop_transmit()
        if self._clock is not None:
            self._clock.cancel()
            self._clock = None
        self._stop_audio()
        self._set_state(link=PttLink.ERROR, error=err.code, talking=())
        self._dispatch(lambda: self._on_remote_talk(False))

    def _on_voice(self, voice: mp.VoiceIn) -> None:
        dec = self._decoders.get(voice.session)
        if dec is None:
            try:
                dec = self._decoders[voice.session] = OpusDecoder()
            except OpusError as exc:
                log.warning("Opus decoder: %s", exc)
                return
        try:
            pcm = dec.decode(voice.opus) if voice.opus else b""
        except OpusError:
            return
        if pcm:
            self._mixer.push(voice.session, pcm)
        if voice.last:
            self._mixer.end(voice.session)

    def _publish_roster(self, sess: ServerSession) -> None:
        channels = build_channels(sess)
        users = build_users(sess, self._talking, self._client.transmitting)
        current = channel_key(sess.host, sess.port, sess.channel_id)
        here = sess.channels.get(sess.channel_id)
        names = tuple(sess.users[s].name for s in sorted(self._talking) if s in sess.users)
        self._set_state(channel=here.name if here else "", users_online=len(sess.users), talking=names)
        self._dispatch(lambda: self._on_roster(channels, users, current))

    async def _run_clock(self) -> None:
        """Every 20 ms: one mixed frame to the speakers; every 100 ms: who is talking."""
        loop = asyncio.get_running_loop()
        next_t = loop.time()
        n = 0
        while True:
            next_t += TICK_S
            delay = next_t - loop.time()
            if delay < -0.2:                  # fell far behind (suspend, heavy load): resync
                next_t = loop.time()
            elif delay > 0:
                await asyncio.sleep(delay)
            frame = self._mixer.tick()
            if frame is not None and self._playback is not None:
                self._playback.write(frame)
            n += 1
            if n % ROSTER_EVERY_TICKS == 0:
                self._check_talking()

    def _check_talking(self) -> None:
        sess = self._client.session
        if sess is None:
            return
        here = {s for s, u in sess.users.items() if u.channel_id == sess.channel_id}
        talking = (self._client.talking() | self._mixer.active()) & here
        if talking != self._talking:
            was_active = bool(self._talking)
            self._talking = talking
            self._publish_roster(sess)
            if bool(talking) != was_active:
                active = bool(talking)
                self._dispatch(lambda: self._on_remote_talk(active))

    # ------------------------------------------------------------------ outgoing (PTT)
    def start_transmit(self) -> bool:
        """Main thread, on the PTT press. Opens the microphone only now."""
        self.tx_error = ""
        if not self.connected or self._mic_factory is None:
            self.tx_error = "not_connected" if not self.connected else "no_microphone"
            return False
        try:
            if self._encoder is None:
                self._encoder = OpusEncoder()
        except OpusError as exc:
            self.tx_error = "no_codec"
            log.warning("Opus encoder: %s", exc)
            return False
        if self._mic is None:
            self._mic = self._mic_factory(self._on_mic_frame, FRAME_BYTES)
        self._client.start_transmit()
        probe = ECHO_PROBE if self.echo_cancel and getattr(self._playback, "playing", False) else ""
        if not self._mic.start(noise_suppression=self.noise_suppression, echo_probe=probe, gain=self.mic_gain):
            self._client.stop_transmit()
            self.tx_error = "no_microphone"
            log.warning("PTT microphone: %s", getattr(self._mic, "error", ""))
            return False
        return True

    def _on_mic_frame(self, pcm: bytes) -> None:                       # GStreamer thread
        enc = self._encoder
        if enc is None or not self._client.transmitting:
            return
        try:
            self._client.send_voice(enc.encode(pcm))
        except (OpusError, ValueError) as exc:
            log.warning("encode: %s", exc)

    def stop_transmit(self) -> None:
        """PTT released, focus lost, time-out or disconnect. Always safe to call."""
        was = self._client.transmitting
        if self._mic is not None and self._mic.running:
            self._mic.stop()                  # waits for the streaming thread: no frame after this
        self._client.stop_transmit()
        enc = self._encoder
        if was and enc is not None:
            with contextlib.suppress(OpusError, ValueError):
                self._client.send_voice(enc.encode(bytes(FRAME_BYTES)), last=True)   # end-of-speech marker

    def set_audio(self, *, noise_suppression: bool, echo_cancel: bool, mic_level: int) -> None:
        self.noise_suppression = noise_suppression
        self.echo_cancel = echo_cancel
        self.mic_gain = max(0.0, min(2.0, mic_level / 70.0))

    def debug_stats(self) -> dict[str, int]:
        return {"sent": self._client.packets_sent, "received": self._client.packets_received,
                "dropped": self._mixer.dropped, "time": int(time.time())}
