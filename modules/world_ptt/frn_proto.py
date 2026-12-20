"""Free Radio Network protocol 2014000: messages and a byte-stream parser. No I/O here.

Written from the official description (https://freeradionetwork.eu/frnprotocol.htm) and checked against
the behaviour of the open-source SvxLink FRN module (GPL, used as a reference only, no code copied).

Server stream after login, one record per client request:
  type byte 0 IDLE                                 nothing more
  type byte 1 DO_TX     + 2 bytes client index     we may send voice now
  type byte 2 VOICE     + 2 bytes index + 325 bytes GSM (WAV49) voice, 200 ms
  type byte 3 CLIENT_LIST + 2 bytes index + count line + count lines
  type byte 4..10 lists (text message, nets, admins, access, block, mute, access mode): count line + lines
Lines end with CR LF (a lone LF is accepted)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

PROTOCOL_VERSION = "2014000"
CLIENT_PC_ONLY = "2"
BAND_PC_ONLY = "PC Only"
VOICE_BYTES = 325
INDEX_BYTES = 2
MAX_LINE = 8192
MAX_LIST = 5000

DT_IDLE, DT_DO_TX, DT_VOICE, DT_CLIENT_LIST = 0, 1, 2, 3
DT_TEXT, DT_NET_NAMES, DT_ADMIN_LIST, DT_ACCESS_LIST, DT_BLOCK_LIST, DT_MUTE_LIST, DT_ACCESS_MODE = range(4, 11)
LIST_NAMES = {DT_TEXT: "text", DT_NET_NAMES: "nets", DT_ADMIN_LIST: "admins", DT_ACCESS_LIST: "access",
              DT_BLOCK_LIST: "blocked", DT_MUTE_LIST: "muted", DT_ACCESS_MODE: "access_mode"}

ACCESS_OK = ("OK", "ADMIN", "NETOWNER", "OWNER")


class FrnProtocolError(ValueError):
    pass


def _clean(value: str, limit: int = 120) -> str:
    """No markup or line breaks inside a field: they would change the message."""
    v = re.sub(r"[<>\r\n\t]", " ", str(value)).strip()
    return v[:limit]


# Operator name rules for new accounts (freeradionetwork.de, "please read", section 4, since 2025-01-01):
# "CALLSIGN, Name". Call sign: capitals and digits (space, "-" and "/" allowed), starts with a capital or a
# digit, at least two characters, not digits only. Name: letters and digits (space, "-" and "/" allowed);
# every run of letters starts with a capital and goes on in lower case. Existing accounts keep their name.
_CALLSIGN_RE = re.compile(r"[A-Z0-9][A-Z0-9 /-]+")
_NAME_RE = re.compile(r"[^\W_]+(?:[ /-]*[^\W_]+)*")
_LETTER_RUN = re.compile(r"[^\W\d_]+")


def callsign_ok(callsign: str) -> bool:
    cs = callsign.strip()
    return bool(_CALLSIGN_RE.fullmatch(cs)) and not re.fullmatch(r"[0-9 /-]+", cs)


def name_ok(name: str) -> bool:
    nm = name.strip()
    if not _NAME_RE.fullmatch(nm):
        return False
    return all(run[0].isupper() and (len(run) == 1 or run[1:].islower()) for run in _LETTER_RUN.findall(nm))


def _suggest_name(name: str) -> str:
    nm = re.sub(r"[^\w /-]|_", "", name).strip()
    return _LETTER_RUN.sub(lambda m: m.group(0).capitalize(), nm)


def _suggest_callsign(callsign: str, name: str) -> str:
    cs = re.sub(r"[^A-Z0-9 /-]", "", (callsign.strip() or name.strip()).upper()).strip()
    return cs


@dataclass(frozen=True)
class FrnAccount:
    """What a PC-only FRN user sends to log in or register. The password is never logged."""
    email: str
    password: str = ""
    callsign: str = ""            # optional call sign
    name: str = ""                # user name shown to others
    country: str = "Poland"
    city: str = ""                # "City" or "City - District" (the district is optional)
    description: str = "Linux Waves"

    @property
    def on(self) -> str:
        """<ON> field: "Callsign, Name" (official format); the name alone when there is no call sign."""
        cs, nm = _clean(self.callsign, 20), _clean(self.name, 40)
        return f"{cs}, {nm}" if cs and nm else (nm or cs)

    def suggested_on(self) -> str:
        """An operator name that follows the rules for new accounts, built from what the user typed."""
        cs, nm = _suggest_callsign(self.callsign, self.name), _suggest_name(self.name)
        return f"{cs}, {nm}" if cs and nm else ""

    def problems(self, *, need_password: bool = True, new_account: bool = False) -> list[str]:
        """new_account: also apply the operator name rules the FRN system checks for new accounts."""
        out = []
        if not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", self.email.strip()):
            out.append("email")
        if need_password and not self.password:
            out.append("password")
        if not self.on:
            out.append("name")
        elif new_account:
            if not callsign_ok(self.callsign):
                out.append("callsign")
            if not name_ok(self.name):
                out.append("name_case")
        if not _clean(self.country):
            out.append("country")
        if not _clean(self.city).strip(" -"):
            out.append("city")
        return out

    def __repr__(self) -> str:                 # keep the password out of logs and tracebacks
        return f"FrnAccount(email={self.email!r}, on={self.on!r}, password={'***' if self.password else ''!r})"


def login_message(acc: FrnAccount, net: str) -> bytes:
    fields = [("VX", PROTOCOL_VERSION), ("EA", _clean(acc.email)), ("PW", _clean(acc.password, 200)),
              ("ON", acc.on), ("CL", CLIENT_PC_ONLY), ("BC", BAND_PC_ONLY), ("DS", _clean(acc.description)),
              ("NN", _clean(acc.country)), ("CT", _clean(acc.city)), ("NT", _clean(net))]
    return ("CT:" + "".join(f"<{k}>{v}</{k}>" for k, v in fields) + "\r\n").encode("utf-8")


def registration_message(acc: FrnAccount) -> bytes:
    """IG request to the SystemManager (TCP 10025). The answer OK means: password sent by e-mail."""
    fields = [("ON", acc.on), ("EA", _clean(acc.email)), ("BC", BAND_PC_ONLY), ("DS", _clean(acc.description)),
              ("NN", _clean(acc.country)), ("CT", _clean(acc.city))]
    return ("IG:" + "".join(f"<{k}>{v}</{k}>" for k, v in fields) + "\r\n").encode("utf-8")


def registration_fields(acc: FrnAccount) -> list[tuple[str, str]]:
    """What registration sends, for showing it to the user before anything leaves the computer."""
    return [("name", acc.on), ("email", _clean(acc.email)), ("band", BAND_PC_ONLY),
            ("description", _clean(acc.description)), ("country", _clean(acc.country)), ("city", _clean(acc.city))]


REGISTRATION_ANSWERS = {"OK": "ok", "NU": "name_taken", "NOK": "rejected"}   # NOK: the reason comes by e-mail


def tag(text: str, name: str) -> str:
    m = re.search(rf"<{name}>(.*?)</{name}>", text, re.S)
    return m.group(1) if m else ""


@dataclass(frozen=True)
class LoginReply:
    version: str
    access: str                   # OK | ADMIN | NETOWNER | OWNER | WRONG | BLOCK | ...
    server_version: str = ""
    info: str = ""                # HTML text about the net
    backup_host: str = ""
    backup_port: int = 0

    @property
    def accepted(self) -> bool:
        return self.access in ACCESS_OK


def parse_login_reply(version_line: str, line: str) -> LoginReply:
    try:
        bport = int(tag(line, "BP") or 0)
    except ValueError:
        bport = 0
    return LoginReply(version_line.strip(), tag(line, "AL").strip().upper(), tag(line, "SV"), tag(line, "MT"),
                      tag(line, "BN"), bport)


@dataclass(frozen=True)
class FrnClient:
    """One entry of the server's client list (the people in our net)."""
    index: int                    # 1-based position in the list; voice packets name the speaker by it
    name: str                     # <ON>
    country: str = ""
    city: str = ""
    band: str = ""
    client_type: str = ""         # 0 crosslink, 1 gateway, 2 PC only
    status: str = ""              # 0 available, 1 not available, 2 absent
    muted: bool = False
    id: str = ""
    description: str = ""

    @property
    def gateway(self) -> bool:
        return self.client_type == "1"


def parse_client(index: int, line: str) -> FrnClient:
    return FrnClient(index, tag(line, "ON"), tag(line, "NN"), tag(line, "CT"), tag(line, "BC"), tag(line, "CL"),
                     tag(line, "S"), tag(line, "M") == "1", tag(line, "ID"), tag(line, "DS"))


# --------------------------------------------------------------------------- stream parser
@dataclass
class Event:
    kind: str                     # login | idle | do_tx | voice | clients | list
    index: int = 0
    data: bytes = b""
    lines: list[str] = field(default_factory=list)
    reply: LoginReply | None = None
    list_name: str = ""


class FrnParser:
    """Feed raw bytes from the server; get complete events. Login first (two lines), then records."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self._login: list[str] | None = []
        self.records = 0

    def feed(self, data: bytes) -> list[Event]:
        self._buf += data
        out: list[Event] = []
        while True:
            ev = self._next()
            if ev is None:
                return out
            out.append(ev)

    def _line(self, start: int) -> tuple[str, int] | None:
        """(line, position after it) or None when no full line is there yet."""
        nl = self._buf.find(b"\n", start)
        if nl < 0:
            if len(self._buf) - start > MAX_LINE:
                raise FrnProtocolError("line too long")
            return None
        text = bytes(self._buf[start:nl]).rstrip(b"\r").decode("utf-8", "replace")
        return text, nl + 1

    def _next(self) -> Event | None:
        if self._login is not None:
            got = self._line(0)
            if got is None:
                return None
            line, end = got
            del self._buf[:end]
            if not line.strip() and not self._login:
                return Event("noise")
            self._login.append(line)
            if len(self._login) < 2:
                return Event("noise")
            version, reply = self._login
            self._login = None
            return Event("login", reply=parse_login_reply(version, reply))
        if not self._buf:
            return None
        t = self._buf[0]
        if t == DT_IDLE:
            del self._buf[:1]
            return Event("idle")
        if t == DT_DO_TX:
            if len(self._buf) < 1 + INDEX_BYTES:
                return None
            idx = int.from_bytes(self._buf[1:3], "big")
            del self._buf[:3]
            return Event("do_tx", index=idx)
        if t == DT_VOICE:
            need = 1 + INDEX_BYTES + VOICE_BYTES
            if len(self._buf) < need:
                return None
            idx = int.from_bytes(self._buf[1:3], "big")
            data = bytes(self._buf[3:need])
            del self._buf[:need]
            return Event("voice", index=idx, data=data)
        if t == DT_CLIENT_LIST or t in LIST_NAMES:
            start = 1 + (INDEX_BYTES if t == DT_CLIENT_LIST else 0)
            if len(self._buf) < start:
                return None
            got = self._line(start)
            if got is None:
                return None
            count_text, pos = got
            try:
                count = int(count_text.strip() or 0)
            except ValueError as exc:
                raise FrnProtocolError(f"bad list count {count_text[:20]!r}") from exc
            if not 0 <= count <= MAX_LIST:
                raise FrnProtocolError("list too long")
            lines = []
            for _ in range(count):
                got = self._line(pos)
                if got is None:
                    return None
                line, pos = got
                lines.append(line)
            idx = int.from_bytes(self._buf[1:3], "big") if t == DT_CLIENT_LIST else 0
            del self._buf[:pos]
            if t == DT_CLIENT_LIST:
                return Event("clients", index=idx, lines=lines)
            return Event("list", lines=lines, list_name=LIST_NAMES[t])
        raise FrnProtocolError(f"unknown record type {t}")


def request(name: str) -> bytes:
    """Client requests: RX0 (ready to receive / stop sending), TX0 (ask to talk), P (poll)."""
    if name not in ("RX0", "TX0", "P"):
        raise ValueError(name)
    return name.encode() + b"\r\n"


def voice_message(packet: bytes) -> bytes:
    if len(packet) != VOICE_BYTES:
        raise ValueError("FRN voice packet must be 325 bytes")
    return b"TX1\r\n" + packet
