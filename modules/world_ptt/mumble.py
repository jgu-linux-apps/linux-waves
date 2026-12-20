"""Mumble client: TLS control connection with voice tunnelled through it (no separate UDP voice socket).

Only this file and servers.py of WORLD PTT touch the network. The client connects only when the user
presses Connect, to the server the user chose, and sends microphone audio only between start_transmit()
and stop_transmit() (the PTT key). Nothing runs after disconnect().

Certificates: a server with a certificate from a public CA is verified normally. Many community Mumble
servers use a self-signed certificate; like the official Mumble client, such a certificate is accepted on
first use and pinned (sha256), and a later change of that certificate is refused."""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import logging
import re
import ssl
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from core.version import VERSION

from . import mumble_proto as mp

log = logging.getLogger(__name__)

CONNECT_TIMEOUT_S = 8.0
SYNC_TIMEOUT_S = 12.0
PING_INTERVAL_S = 15.0
TALK_HOLD_S = 0.35            # a user counts as talking for this long after their last voice packet


class MumbleError(Exception):
    """Connection failed; .code is a stable key the UI translates."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


@dataclass
class ServerSession:
    host: str
    port: int
    username: str
    session: int = 0
    welcome: str = ""
    max_bandwidth: int = 0
    self_signed: bool = False
    fingerprint: str = ""
    channels: dict[int, mp.ChannelInfo] = field(default_factory=dict)
    users: dict[int, mp.UserInfo] = field(default_factory=dict)

    @property
    def me(self) -> mp.UserInfo | None:
        return self.users.get(self.session)

    @property
    def channel_id(self) -> int:
        me = self.me
        return me.channel_id if me else 0


EventCallback = Callable[[str, object], None]
CertStore = Callable[[str], str | None]
CertSave = Callable[[str, str], None]

_TAG = re.compile(r"<[^>]+>")
_BR = re.compile(r"<\s*(br|/p|/div|/li)\s*/?>", re.I)


def strip_html(text: str, limit: int = 600) -> str:
    """Mumble sends welcome texts and comments as HTML; the UI shows plain text."""
    import html as _html
    t = _BR.sub("\n", text or "")
    t = _html.unescape(_TAG.sub("", t))
    t = "\n".join(line.strip() for line in t.splitlines())
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t[:limit]


def _fingerprint(der: bytes | None) -> str:
    return hashlib.sha256(der or b"").hexdigest()


class MumbleClient:
    """One connection. Events (called on the asyncio thread; the app moves them to the GTK thread):

    ("roster", ServerSession)   channels/users changed
    ("voice", VoiceIn)          an Opus packet from a user
    ("text", (actor name, text))
    ("closed", MumbleError | None)  connection ended (None after disconnect())"""

    def __init__(self, on_event: EventCallback, *, cert_lookup: CertStore | None = None,
                 cert_save: CertSave | None = None, connect_timeout_s: float = CONNECT_TIMEOUT_S,
                 sync_timeout_s: float = SYNC_TIMEOUT_S, ping_interval_s: float = PING_INTERVAL_S,
                 verify_ca: bool = True) -> None:
        self._on_event = on_event
        self._cert_lookup = cert_lookup or (lambda _k: None)
        self._cert_save = cert_save or (lambda _k, _v: None)
        self.connect_timeout_s = connect_timeout_s
        self.sync_timeout_s = sync_timeout_s
        self.ping_interval_s = ping_interval_s
        self.verify_ca = verify_ca
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._tasks: list[asyncio.Task] = []
        self._loop: asyncio.AbstractEventLoop | None = None
        self._closing = False
        self._seq = 0
        self._last_voice: dict[int, float] = {}
        self.session: ServerSession | None = None
        self.transmitting = False
        self.packets_sent = 0
        self.packets_received = 0

    # ------------------------------------------------------------------ connection
    @property
    def connected(self) -> bool:
        return self._writer is not None and self.session is not None and not self._closing

    async def connect(self, host: str, port: int, username: str, password: str = "") -> ServerSession:
        await self.disconnect()
        self._closing = False
        self._loop = asyncio.get_running_loop()
        key = f"{host}:{port}"
        reader, writer, self_signed, fp = await self._open_tls(host, port, key)
        sess = ServerSession(host, port, username, self_signed=self_signed, fingerprint=fp)
        try:
            writer.write(mp.version_msg(f"Linux Waves {VERSION}"))
            writer.write(mp.authenticate_msg(username, password))
            writer.write(mp.ping_msg(int(time.time() * 1000)))
            await writer.drain()
            await asyncio.wait_for(self._sync(reader, sess), self.sync_timeout_s)
        except asyncio.TimeoutError:
            self._abort(writer)
            raise MumbleError("timeout", "no answer from the server") from None
        except asyncio.CancelledError:          # the user pressed Cancel while connecting
            self._abort(writer)
            raise
        except MumbleError:
            self._abort(writer)
            raise
        except (OSError, ssl.SSLError, asyncio.IncompleteReadError, mp.ProtocolError) as exc:
            self._abort(writer)
            raise MumbleError("dropped", str(exc)) from exc
        if self_signed and fp:
            self._cert_save(key, fp)          # pinned only after a successful login
        self._reader, self._writer, self.session = reader, writer, sess
        self._seq = 0
        self._tasks = [asyncio.create_task(self._read_loop(reader)), asyncio.create_task(self._ping_loop())]
        return sess

    async def _open_tls(self, host: str, port: int, key: str):
        pinned = self._cert_lookup(key)
        if self.verify_ca and not pinned:
            ctx = ssl.create_default_context()
            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(host, port, ssl=ctx, server_hostname=host), self.connect_timeout_s)
                fp = _fingerprint(writer.get_extra_info("ssl_object").getpeercert(binary_form=True))
                return reader, writer, False, fp
            except ssl.SSLCertVerificationError:
                log.info("%s: no public CA certificate, falling back to trust on first use", key)
            except asyncio.TimeoutError:
                raise MumbleError("timeout", "server did not answer") from None
            except ssl.SSLError as exc:
                raise MumbleError("tls", str(exc)) from exc
            except OSError as exc:
                raise MumbleError("unreachable", str(exc)) from exc
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port, ssl=ctx, server_hostname=host), self.connect_timeout_s)
        except asyncio.TimeoutError:
            raise MumbleError("timeout", "server did not answer") from None
        except ssl.SSLError as exc:
            raise MumbleError("tls", str(exc)) from exc
        except OSError as exc:
            raise MumbleError("unreachable", str(exc)) from exc
        fp = _fingerprint(writer.get_extra_info("ssl_object").getpeercert(binary_form=True))
        if pinned and pinned != fp:
            self._abort(writer)
            raise MumbleError("cert_changed", f"expected {pinned[:16]}…, got {fp[:16]}…")
        return reader, writer, True, fp

    async def _sync(self, reader: asyncio.StreamReader, sess: ServerSession) -> None:
        while True:
            kind, payload = await self._read_frame(reader)
            if kind == mp.REJECT:
                reason, text = mp.reject_info(mp.pb_decode(payload))
                raise MumbleError(f"reject_{reason}", strip_html(text))
            self._handle(kind, payload, sess, during_sync=True)
            if kind == mp.SERVERSYNC:
                return

    @staticmethod
    async def _read_frame(reader: asyncio.StreamReader) -> tuple[int, bytes]:
        head = await reader.readexactly(mp.HEADER.size)
        kind, size = mp.HEADER.unpack(head)
        if size > mp.MAX_FRAME:
            raise mp.ProtocolError(f"frame too large ({size} bytes)")
        return kind, await reader.readexactly(size)

    def _handle(self, kind: int, payload: bytes, sess: ServerSession, during_sync: bool = False) -> None:
        if kind == mp.UDPTUNNEL:
            try:
                voice = mp.parse_voice_in(payload)
            except mp.ProtocolError:
                return
            if voice is not None and voice.session != sess.session:
                self.packets_received += 1
                self._last_voice[voice.session] = time.monotonic()
                self._emit("voice", voice)
            return
        if kind == mp.PING:
            return
        d = mp.pb_decode(payload)
        changed = False
        if kind == mp.CHANNELSTATE:
            changed = mp.apply_channel_state(sess.channels, d) is not None
        elif kind == mp.CHANNELREMOVE:
            cid = mp._first(d, 1)
            changed = sess.channels.pop(cid, None) is not None
        elif kind == mp.USERSTATE:
            changed = mp.apply_user_state(sess.users, d) is not None
        elif kind == mp.USERREMOVE:
            session = mp._first(d, 1)
            changed = sess.users.pop(session, None) is not None
            self._last_voice.pop(session, None)
            if session == sess.session and not during_sync:
                reason = mp._text(d, 3) or ""
                self._emit_close(MumbleError("kicked", strip_html(reason)))
        elif kind == mp.SERVERSYNC:
            sess.session, welcome, sess.max_bandwidth = mp.server_sync_info(d)
            sess.welcome = strip_html(welcome)
            changed = True
        elif kind == mp.TEXTMESSAGE:
            actor, text = mp.text_message_info(d)
            name = sess.users[actor].name if actor in sess.users else ""
            self._emit("text", (name, strip_html(text)))
        elif kind == mp.PERMISSIONDENIED:
            self._emit("denied", strip_html(mp.permission_denied_info(d)))
        if changed and not during_sync:
            self._emit("roster", sess)

    async def _read_loop(self, reader: asyncio.StreamReader) -> None:
        err: MumbleError | None = None
        try:
            while True:
                kind, payload = await self._read_frame(reader)
                if self.session is None:
                    break
                self._handle(kind, payload, self.session)
        except asyncio.CancelledError:
            return
        except (asyncio.IncompleteReadError, ConnectionError, ssl.SSLError, OSError) as exc:
            err = MumbleError("dropped", str(exc) or "connection closed by the server")
        except mp.ProtocolError as exc:
            err = MumbleError("protocol", str(exc))
        if not self._closing:
            self._emit_close(err or MumbleError("dropped"))

    async def _ping_loop(self) -> None:
        with contextlib.suppress(asyncio.CancelledError):
            while True:
                await asyncio.sleep(self.ping_interval_s)
                self._send(mp.ping_msg(int(time.time() * 1000)))

    def _emit(self, kind: str, data: object) -> None:
        try:
            self._on_event(kind, data)
        except Exception:
            log.exception("Mumble event handler failed (%s)", kind)

    def _emit_close(self, err: MumbleError | None) -> None:
        if self._closing:
            return
        self._closing = True
        writer = self._writer
        self._writer = self._reader = None
        self.transmitting = False
        for t in self._tasks:
            if t is not asyncio.current_task():
                t.cancel()
        self._tasks = []
        if writer is not None:
            self._abort(writer)
        self._emit("closed", err)

    @staticmethod
    def _abort(writer: asyncio.StreamWriter) -> None:
        with contextlib.suppress(Exception):
            writer.transport.abort()

    async def disconnect(self) -> None:
        writer = self._writer
        if writer is None and not self._tasks:
            self.session = None
            return
        self._closing = True
        self.transmitting = False
        tasks, self._tasks = self._tasks, []
        for t in tasks:
            t.cancel()
        for t in tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await t
        self._writer = self._reader = None
        if writer is not None:
            with contextlib.suppress(Exception):
                writer.close()
                await asyncio.wait_for(writer.wait_closed(), 2)
            self._abort(writer)
        self.session = None
        self._last_voice.clear()
        self._emit("closed", None)

    # ------------------------------------------------------------------ actions
    def _send(self, data: bytes) -> bool:
        writer = self._writer
        if writer is None or writer.is_closing():
            return False
        writer.write(data)
        return True

    async def join(self, channel_id: int) -> None:
        sess = self.session
        if sess is None:
            raise MumbleError("not_connected")
        self._send(mp.join_channel_msg(sess.session, channel_id))
        if self._writer is not None:
            await self._writer.drain()

    async def send_text(self, text: str) -> None:
        sess = self.session
        if sess is None:
            raise MumbleError("not_connected")
        self._send(mp.text_message_msg(sess.channel_id, text))

    def start_transmit(self) -> None:
        self.transmitting = self.connected

    def send_voice(self, opus: bytes, last: bool = False) -> None:
        """Thread-safe: called from the microphone thread with one encoded 20 ms frame."""
        loop = self._loop
        if loop is None or not (self.transmitting or last):
            return
        packet = mp.frame(mp.UDPTUNNEL, mp.voice_packet_out(self._seq, opus, last))
        self._seq += 2                              # sequence counts 10 ms units
        if last:
            self.transmitting = False
        with contextlib.suppress(RuntimeError):     # loop already closed at shutdown
            loop.call_soon_threadsafe(self._send_counted, packet)

    def _send_counted(self, packet: bytes) -> None:
        if self._send(packet):
            self.packets_sent += 1

    def stop_transmit(self) -> None:
        self.transmitting = False

    def talking(self, now: float | None = None) -> set[int]:
        now = time.monotonic() if now is None else now
        return {s for s, t in self._last_voice.items() if now - t < TALK_HOLD_S}
