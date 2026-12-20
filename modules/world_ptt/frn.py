"""Free Radio Network client (PC-only user): login, client list, receive voice, push-to-talk.

One TCP connection to an FRN server (usually port 10024), plain text as the protocol defines it. Never
reconnects by itself and never transmits on its own: voice is sent only between request_transmit() and
stop_transmit(), and only after the server granted the floor (DO_TX). Registration talks to the FRN
SystemManager (TCP 10025) only when the user asks for it.

Callbacks run on the asyncio thread: on_event(kind, data) with kind in
  clients (list[FrnClient]), voice ((index, 325 bytes)), tx_granted (None), tx_denied (str),
  list ((name, lines)), closed (FrnError or None)."""
from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable

from modules.world_ptt import frn_proto as fp

log = logging.getLogger(__name__)

CONNECT_TIMEOUT_S = 10.0
LOGIN_TIMEOUT_S = 15.0
SILENCE_TIMEOUT_S = 30.0          # no answer to our polls for this long: connection is dead
POLL_IDLE_S = 0.10                # pause between polls while nobody talks
TX_GRANT_TIMEOUT_S = 5.0
REGISTER_TIMEOUT_S = 30.0
DEFAULT_SYSMAN = ("sysman.freeradionetwork.eu", 10025)


class FrnError(Exception):
    """code: unreachable | timeout | wrong_login | blocked | refused | protocol | closed"""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


class FrnClient:
    def __init__(self, on_event: Callable[[str, object], None]) -> None:
        self._on_event = on_event
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._task: asyncio.Task | None = None
        self._poll_task: asyncio.Task | None = None
        self._grant_timer: asyncio.TimerHandle | None = None
        self._answered: asyncio.Event | None = None   # created on the loop in connect()
        self.reply: fp.LoginReply | None = None
        self.clients: list[fp.FrnClient] = []
        self.host = ""
        self.port = 0
        self.net = ""
        self.tx_state = "idle"         # idle | waiting | granted
        self.packets_sent = 0
        self.packets_received = 0
        self._closing = False

    # ------------------------------------------------------------------ connect
    @property
    def connected(self) -> bool:
        return self._writer is not None and self.reply is not None and self.reply.accepted

    @property
    def transmitting(self) -> bool:
        return self.tx_state == "granted"

    async def connect(self, host: str, port: int, account: fp.FrnAccount, net: str) -> fp.LoginReply:
        await self.disconnect()
        self._closing = False
        self.host, self.port, self.net = host, port, net
        try:
            self._reader, self._writer = await asyncio.wait_for(asyncio.open_connection(host, port),
                                                                CONNECT_TIMEOUT_S)
        except (OSError, asyncio.TimeoutError) as exc:
            raise FrnError("unreachable", str(exc) or "timeout") from exc
        parser = fp.FrnParser()
        self._write(fp.login_message(account, net))
        log.info("FRN: logging in to %s:%d net %r as %r", host, port, net, account.on)
        try:
            reply = await asyncio.wait_for(self._read_login(parser), LOGIN_TIMEOUT_S)
        except asyncio.TimeoutError as exc:
            await self._close_socket()
            raise FrnError("timeout", "no login answer") from exc
        except (FrnError, fp.FrnProtocolError, OSError) as exc:
            await self._close_socket()
            raise exc if isinstance(exc, FrnError) else FrnError("protocol", str(exc)) from exc
        self.reply = reply
        if not reply.accepted:
            await self._close_socket()
            code = {"WRONG": "wrong_login", "BLOCK": "blocked"}.get(reply.access, "refused")
            raise FrnError(code, reply.access)
        self._write(fp.request("RX0"))
        self._answered = asyncio.Event()
        self._answered.set()
        self._task = asyncio.create_task(self._read_loop(parser))
        self._poll_task = asyncio.create_task(self._poll_loop())
        log.info("FRN: logged in (%s, server %s)", reply.access, reply.server_version)
        return reply

    async def _read_login(self, parser: fp.FrnParser) -> fp.LoginReply:
        assert self._reader is not None
        while True:
            data = await self._reader.read(4096)
            if not data:
                raise FrnError("closed", "server closed the connection during login")
            for ev in parser.feed(data):
                if ev.kind == "login" and ev.reply is not None:
                    return ev.reply

    # ------------------------------------------------------------------ loops
    async def _read_loop(self, parser: fp.FrnParser) -> None:
        assert self._reader is not None
        err: FrnError | None = None
        try:
            while True:
                data = await self._reader.read(65536)
                if not data:
                    err = FrnError("closed", "server closed the connection")
                    break
                for ev in parser.feed(data):
                    self._handle(ev)
        except asyncio.CancelledError:
            raise
        except fp.FrnProtocolError as exc:
            err = FrnError("protocol", str(exc))
        except OSError as exc:
            err = FrnError("closed", str(exc))
        await self._end(err)

    async def _poll_loop(self) -> None:
        """Ask the server for news. One request in flight; none while we are talking."""
        loop = asyncio.get_running_loop()
        last_answer = loop.time()
        assert self._answered is not None
        try:
            while True:
                try:
                    await asyncio.wait_for(self._answered.wait(), 1.0)
                except asyncio.TimeoutError:
                    if self.tx_state == "idle" and loop.time() - last_answer > SILENCE_TIMEOUT_S:
                        await self._end(FrnError("timeout", "server stopped answering"))
                        return
                    continue
                last_answer = loop.time()
                if self.tx_state != "idle":
                    await asyncio.sleep(0.05)
                    continue
                self._answered.clear()
                self._write(fp.request("P"))
        except asyncio.CancelledError:
            pass

    def _handle(self, ev: fp.Event) -> None:
        assert self._answered is not None
        if ev.kind == "idle":
            asyncio.get_running_loop().call_later(POLL_IDLE_S, self._answered.set)
            return
        if ev.kind == "voice":
            self.packets_received += 1
            self._answered.set()
            self._on_event("voice", (ev.index, ev.data))
        elif ev.kind == "clients":
            self.clients = [fp.parse_client(i + 1, line) for i, line in enumerate(ev.lines)]
            self._answered.set()
            self._on_event("clients", list(self.clients))
        elif ev.kind == "list":
            self._answered.set()
            self._on_event("list", (ev.list_name, ev.lines))
        elif ev.kind == "do_tx":
            self._answered.set()
            if self.tx_state == "waiting":
                self._cancel_grant_timer()
                self.tx_state = "granted"
                self._on_event("tx_granted", None)

    # ------------------------------------------------------------------ push-to-talk
    def request_transmit(self) -> None:
        """PTT pressed: ask the server for the floor (TX0). Voice is sent only after DO_TX."""
        if not self.connected or self.tx_state != "idle":
            return
        self.tx_state = "waiting"
        self._write(fp.request("TX0"))
        self._grant_timer = asyncio.get_running_loop().call_later(TX_GRANT_TIMEOUT_S, self._grant_timeout)

    def _grant_timeout(self) -> None:
        self._grant_timer = None
        if self.tx_state == "waiting":
            self.tx_state = "idle"
            self._write(fp.request("RX0"))
            self._on_event("tx_denied", "no_answer")

    def _cancel_grant_timer(self) -> None:
        if self._grant_timer is not None:
            self._grant_timer.cancel()
            self._grant_timer = None

    def send_voice(self, packet: bytes) -> bool:
        """One 325-byte GSM packet (200 ms). Dropped unless the floor is ours."""
        if self.tx_state != "granted" or self._writer is None:
            return False
        self._write(fp.voice_message(packet))
        self.packets_sent += 1
        return True

    def stop_transmit(self) -> None:
        """PTT released: the last packets are already queued in order, then RX0 gives the floor back."""
        self._cancel_grant_timer()
        if self.tx_state == "idle":
            return
        self.tx_state = "idle"
        if self._writer is not None:
            self._write(fp.request("RX0"))
        if self._answered is not None:
            self._answered.set()

    # ------------------------------------------------------------------ close
    def _write(self, data: bytes) -> None:
        if self._writer is not None and not self._writer.is_closing():
            self._writer.write(data)

    async def _end(self, err: FrnError | None) -> None:
        if self._closing:
            return
        self._closing = True
        self.tx_state = "idle"
        self._cancel_grant_timer()
        poll, self._poll_task = self._poll_task, None
        if poll is not None and poll is not asyncio.current_task():
            poll.cancel()
        await self._close_socket()
        self.reply = None
        self._on_event("closed", err)

    async def disconnect(self) -> None:
        if self._writer is None and self._task is None:
            return
        self._closing = True
        self.stop_transmit()
        for t in (self._poll_task, self._task):
            if t is not None and t is not asyncio.current_task():
                t.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await t
        self._poll_task = self._task = None
        await self._close_socket()
        self.reply = None
        self.clients = []

    async def _close_socket(self) -> None:
        w, self._writer = self._writer, None
        self._reader = None
        if w is not None:
            w.close()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(w.wait_closed(), 2.0)


async def register(account: fp.FrnAccount, sysman: tuple[str, int] = DEFAULT_SYSMAN) -> str:
    """Ask the SystemManager for an account. Returns 'ok' (password sent by e-mail), 'name_taken', 'rejected'
    (the reason is sent by e-mail), or raises.
    Call only after the user saw registration_fields() and confirmed."""
    problems = account.problems(need_password=False, new_account=True)
    if problems:
        raise ValueError(",".join(problems))
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(*sysman), CONNECT_TIMEOUT_S)
    except (OSError, asyncio.TimeoutError) as exc:
        raise FrnError("unreachable", str(exc) or "timeout") from exc
    try:
        writer.write(fp.registration_message(account))
        await writer.drain()
        line = await asyncio.wait_for(reader.readline(), REGISTER_TIMEOUT_S)
    except asyncio.TimeoutError as exc:
        raise FrnError("timeout", "no answer from the FRN system manager") from exc
    finally:
        writer.close()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(writer.wait_closed(), 2.0)
    answer = line.decode("latin-1").strip()
    if answer in fp.REGISTRATION_ANSWERS:
        return fp.REGISTRATION_ANSWERS[answer]
    raise FrnError("refused", answer[:80] or "empty answer")
