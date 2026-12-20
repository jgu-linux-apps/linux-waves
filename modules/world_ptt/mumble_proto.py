"""Mumble wire format, without the network: TCP framing, the protobuf messages Linux Waves uses, Mumble's
own varint and the legacy (pre-1.5) Opus voice packet, which every Mumble server still accepts.

Only the fields needed here are encoded; unknown fields are skipped when decoding (protobuf rules), so a
newer server is fine. No protobuf library is required.

TCP frame:  type u16 BE | length u32 BE | payload       (type 1 = UDPTunnel: payload is a voice packet)
Voice out:  header (4 << 5 | target) | varint seq | varint (len | 0x2000 if last) | opus
Voice in:   header | varint session | varint seq | varint (len | 0x2000 if last) | opus [| position]"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

# message types (Mumble.proto order)
VERSION, UDPTUNNEL, AUTHENTICATE, PING, REJECT, SERVERSYNC, CHANNELREMOVE, CHANNELSTATE = range(8)
USERREMOVE, USERSTATE, BANLIST, TEXTMESSAGE, PERMISSIONDENIED = 8, 9, 10, 11, 12
CRYPTSETUP, CODECVERSION, SERVERCONFIG = 15, 21, 24

MAX_FRAME = 8 * 1024 * 1024            # textures/comments can be large; anything bigger is refused
HEADER = struct.Struct(">HI")

VOICE_OPUS = 4
VOICE_PING = 1
TERMINATOR = 0x2000

# announced protocol version: 1.4.0 -> the server talks the legacy voice format to us
CLIENT_VERSION = (1 << 16) | (4 << 8) | 0
CLIENT_VERSION_V2 = (1 << 48) | (4 << 32)

REJECT_REASONS = {0: "none", 1: "wrong_version", 2: "invalid_username", 3: "wrong_user_password",
                  4: "wrong_server_password", 5: "username_in_use", 6: "server_full", 7: "no_certificate",
                  8: "authenticator_fail", 9: "no_new_connections"}


class ProtocolError(ValueError):
    pass


# ---------------------------------------------------------------- protobuf (subset)
def _pb_varint(value: int) -> bytes:
    if value < 0:
        value &= (1 << 64) - 1
    out = bytearray()
    while True:
        b = value & 0x7F
        value >>= 7
        if value:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _pb_read_varint(data: bytes, pos: int) -> tuple[int, int]:
    result = shift = 0
    while True:
        if pos >= len(data):
            raise ProtocolError("truncated varint")
        b = data[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7
        if shift > 63:
            raise ProtocolError("varint too long")


def pb_encode(fields: list[tuple[int, object]]) -> bytes:
    """[(field number, value)] -> bytes. int/bool -> varint, str/bytes -> length-delimited, float -> fixed32."""
    out = bytearray()
    for num, value in fields:
        if value is None:
            continue
        if isinstance(value, bool) or isinstance(value, int):
            out += _pb_varint(num << 3 | 0) + _pb_varint(int(value))
        elif isinstance(value, float):
            out += _pb_varint(num << 3 | 5) + struct.pack("<f", value)
        else:
            raw = value.encode("utf-8") if isinstance(value, str) else bytes(value)
            out += _pb_varint(num << 3 | 2) + _pb_varint(len(raw)) + raw
    return bytes(out)


def pb_decode(data: bytes) -> dict[int, list]:
    """bytes -> {field number: [values]} (varints as int, length-delimited as bytes, fixed as raw ints)."""
    out: dict[int, list] = {}
    pos = 0
    while pos < len(data):
        key, pos = _pb_read_varint(data, pos)
        num, wire = key >> 3, key & 7
        if wire == 0:
            value, pos = _pb_read_varint(data, pos)
        elif wire == 2:
            n, pos = _pb_read_varint(data, pos)
            if pos + n > len(data):
                raise ProtocolError("truncated field")
            value, pos = data[pos:pos + n], pos + n
        elif wire == 5:
            if pos + 4 > len(data):
                raise ProtocolError("truncated fixed32")
            value, pos = struct.unpack_from("<I", data, pos)[0], pos + 4
        elif wire == 1:
            if pos + 8 > len(data):
                raise ProtocolError("truncated fixed64")
            value, pos = struct.unpack_from("<Q", data, pos)[0], pos + 8
        else:
            raise ProtocolError(f"unsupported wire type {wire}")
        out.setdefault(num, []).append(value)
    return out


def _first(d: dict[int, list], num: int, default=None):
    v = d.get(num)
    return v[0] if v else default


def _text(d: dict[int, list], num: int) -> str | None:
    v = _first(d, num)
    return None if v is None else bytes(v).decode("utf-8", "replace")


# ---------------------------------------------------------------- framing
def frame(msg_type: int, payload: bytes) -> bytes:
    return HEADER.pack(msg_type, len(payload)) + payload


def version_msg(release: str) -> bytes:
    return frame(VERSION, pb_encode([(1, CLIENT_VERSION), (2, release), (3, "Linux"), (4, ""),
                                     (5, CLIENT_VERSION_V2)]))


def authenticate_msg(username: str, password: str = "") -> bytes:
    return frame(AUTHENTICATE, pb_encode([(1, username), (2, password or None), (5, True)]))


def ping_msg(timestamp: int) -> bytes:
    return frame(PING, pb_encode([(1, timestamp)]))


def join_channel_msg(session: int, channel_id: int) -> bytes:
    return frame(USERSTATE, pb_encode([(1, session), (5, channel_id)]))


def self_mute_msg(session: int, muted: bool) -> bytes:
    return frame(USERSTATE, pb_encode([(1, session), (9, muted)]))


def text_message_msg(channel_id: int, message: str) -> bytes:
    return frame(TEXTMESSAGE, pb_encode([(3, channel_id), (5, message)]))


# ---------------------------------------------------------------- decoded messages
@dataclass
class ChannelInfo:
    id: int
    parent: int | None = None
    name: str = ""
    description: str = ""
    position: int = 0
    max_users: int = 0
    can_enter: bool = True
    temporary: bool = False


@dataclass
class UserInfo:
    session: int
    name: str = ""
    channel_id: int = 0
    mute: bool = False
    deaf: bool = False
    self_mute: bool = False
    self_deaf: bool = False
    suppress: bool = False


@dataclass
class Message:
    type: int
    fields: dict[int, list] = field(default_factory=dict)


def apply_channel_state(channels: dict[int, ChannelInfo], d: dict[int, list]) -> ChannelInfo | None:
    cid = _first(d, 1)
    if cid is None:
        return None
    ch = channels.setdefault(cid, ChannelInfo(cid))
    if 2 in d:
        ch.parent = _first(d, 2)
    if 3 in d:
        ch.name = _text(d, 3) or ""
    if 5 in d:
        ch.description = _text(d, 5) or ""
    if 8 in d:
        ch.temporary = bool(_first(d, 8))
    if 9 in d:
        pos = _first(d, 9)
        ch.position = pos - (1 << 32) if pos >= 1 << 31 else pos      # int32 sent as varint
    if 11 in d:
        ch.max_users = _first(d, 11)
    if 13 in d:
        ch.can_enter = bool(_first(d, 13))
    return ch


def apply_user_state(users: dict[int, UserInfo], d: dict[int, list]) -> UserInfo | None:
    session = _first(d, 1)
    if session is None:
        return None
    u = users.setdefault(session, UserInfo(session))
    if 3 in d:
        u.name = _text(d, 3) or ""
    if 5 in d:
        u.channel_id = _first(d, 5)
    for num, attr in ((6, "mute"), (7, "deaf"), (8, "suppress"), (9, "self_mute"), (10, "self_deaf")):
        if num in d:
            setattr(u, attr, bool(_first(d, num)))
    return u


def reject_info(d: dict[int, list]) -> tuple[str, str]:
    return REJECT_REASONS.get(_first(d, 1, 0), "unknown"), _text(d, 2) or ""


def server_sync_info(d: dict[int, list]) -> tuple[int, str, int]:
    """(own session, welcome text, max bandwidth)"""
    return _first(d, 1, 0), _text(d, 3) or "", _first(d, 2, 0)


def text_message_info(d: dict[int, list]) -> tuple[int | None, str]:
    return _first(d, 1), _text(d, 5) or ""


def permission_denied_info(d: dict[int, list]) -> str:
    return _text(d, 4) or ""


# ---------------------------------------------------------------- Mumble varint (voice packets)
def mvarint(value: int) -> bytes:
    if value < 0:
        raise ValueError("negative values are not used here")
    if value < 0x80:
        return bytes([value])
    if value < 0x4000:
        return bytes([0x80 | (value >> 8), value & 0xFF])
    if value < 0x200000:
        return bytes([0xC0 | (value >> 16), (value >> 8) & 0xFF, value & 0xFF])
    if value < 0x10000000:
        return bytes([0xE0 | (value >> 24), (value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF])
    if value < 1 << 32:
        return b"\xF0" + struct.pack(">I", value)
    return b"\xF4" + struct.pack(">Q", value)


def read_mvarint(data: bytes, pos: int) -> tuple[int, int]:
    if pos >= len(data):
        raise ProtocolError("truncated voice varint")
    b = data[pos]
    if b & 0x80 == 0:
        return b, pos + 1
    if b & 0xC0 == 0x80:
        n = 2
    elif b & 0xE0 == 0xC0:
        n = 3
    elif b & 0xF0 == 0xE0:
        n = 4
    elif b & 0xFC == 0xF0:
        n = 5
    elif b & 0xFC == 0xF4:
        n = 9
    elif b & 0xFC == 0xF8:                   # negative recursive
        v, p = read_mvarint(data, pos + 1)
        return ~v, p
    else:
        return ~(b & 0x03), pos + 1          # 111111xx: inverted small negative
    if pos + n > len(data):
        raise ProtocolError("truncated voice varint")
    rest = data[pos + 1:pos + n]
    if n == 5:
        return struct.unpack(">I", rest)[0], pos + n
    if n == 9:
        return struct.unpack(">Q", rest)[0], pos + n
    mask = {2: 0x3F, 3: 0x1F, 4: 0x0F}[n]
    value = b & mask
    for byte in rest:
        value = (value << 8) | byte
    return value, pos + n


def voice_packet_out(sequence: int, opus: bytes, last: bool, target: int = 0) -> bytes:
    """Client -> server legacy Opus packet (for UDPTunnel)."""
    size = len(opus) | (TERMINATOR if last else 0)
    return bytes([(VOICE_OPUS << 5) | (target & 0x1F)]) + mvarint(sequence) + mvarint(size) + opus


@dataclass(frozen=True)
class VoiceIn:
    session: int
    sequence: int
    opus: bytes
    last: bool


def parse_voice_in(packet: bytes) -> VoiceIn | None:
    """Server -> client legacy packet. Returns None for non-Opus (old CELT/Speex) and voice pings."""
    if not packet:
        return None
    kind = packet[0] >> 5
    if kind != VOICE_OPUS:
        return None
    session, pos = read_mvarint(packet, 1)
    sequence, pos = read_mvarint(packet, pos)
    size, pos = read_mvarint(packet, pos)
    last = bool(size & TERMINATOR)
    size &= 0x1FFF
    if pos + size > len(packet):
        raise ProtocolError("truncated voice data")
    return VoiceIn(session, sequence, bytes(packet[pos:pos + size]), last)


def voice_packet_in(session: int, sequence: int, opus: bytes, last: bool) -> bytes:
    """Server -> client packet (used by the test server)."""
    size = len(opus) | (TERMINATOR if last else 0)
    return bytes([VOICE_OPUS << 5]) + mvarint(session) + mvarint(sequence) + mvarint(size) + opus


def parse_voice_out(packet: bytes) -> tuple[int, bytes, bool]:
    """Client -> server packet (used by the test server): (sequence, opus, last)."""
    if not packet or packet[0] >> 5 != VOICE_OPUS:
        raise ProtocolError("not an Opus packet")
    sequence, pos = read_mvarint(packet, 1)
    size, pos = read_mvarint(packet, pos)
    last = bool(size & TERMINATOR)
    size &= 0x1FFF
    return sequence, bytes(packet[pos:pos + size]), last


# ---------------------------------------------------------------- UDP ping (server list)
PING_REQUEST = struct.Struct(">I8s")
PING_REPLY = struct.Struct(">I8sIII")


def ping_request(ident: bytes) -> bytes:
    return PING_REQUEST.pack(0, ident[:8].ljust(8, b"\0"))


def parse_ping_reply(data: bytes) -> tuple[str, bytes, int, int, int]:
    """(version, ident, users, max users, bandwidth)"""
    if len(data) < PING_REPLY.size:
        raise ProtocolError("short ping reply")
    ver, ident, users, max_users, bw = PING_REPLY.unpack_from(data)
    return f"{ver >> 16}.{(ver >> 8) & 0xFF}.{ver & 0xFF}", ident, users, max_users, bw
