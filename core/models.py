"""Plain data types shared by modules and the UI."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RadioState(str, Enum):
    OFFLINE = "OFFLINE"
    IDLE = "IDLE"      # ready, listening, nobody talking
    TX = "TX"          # we are transmitting (demo: nothing leaves the computer)
    RX = "RX"          # somebody on the channel is talking (demo: simulated)


class ChannelKind(str, Enum):
    PUBLIC = "public"
    PRIVATE = "private"


class StationKind(str, Enum):
    PTT = "ptt"        # internet push-to-talk station
    SDR = "sdr"        # web software-defined radio receiver


class UserStatus(str, Enum):
    RX = "RX"
    TX = "TX"
    IDLE = "Idle"


@dataclass(frozen=True)
class Channel:
    id: str
    name: str
    kind: ChannelKind
    users: int
    description: str = ""
    favorite: bool = False


@dataclass(frozen=True)
class User:
    callsign: str
    country: str        # ISO 3166-1 alpha-2
    status: UserStatus


@dataclass(frozen=True)
class Station:
    id: str
    name: str
    kind: StationKind
    lat: float
    lon: float
    city: str
    country: str
    users: int = 0
    detail: str = ""
    users_max: int = 0
    address: str = ""          # set for real public receivers (KiwiSDR directory): connectable
    protocol: str = ""         # voice servers: "mumble" or "frn"
    online: bool | None = None # voice servers: last check (None = not checked yet)


@dataclass(frozen=True)
class Link:
    """A line drawn on the map between two stations. In v0.0.1 every link is illustrative only."""
    a: str
    b: str
    demo: bool = True


@dataclass
class AudioSettings:
    """UI-side values only. Nothing here touches a real audio device in v0.0.1."""
    mic_level: int = 70
    speaker_level: int = 80
    noise_gate: bool = True
    echo_cancel: bool = True
    receiver_hush: bool = True


@dataclass(frozen=True)
class SpectrumFrame:
    start_hz: float
    stop_hz: float
    bins: tuple[float, ...]     # dB values, low to high frequency
    marker_hz: float
    synthetic: bool = True
    peak_db: float = field(default=-120.0)


@dataclass(frozen=True)
class SpectrumSource:
    """Where the analyser's data come from. Synthetic data are never shown as received."""
    kind: str = "demo"           # "real" (KiwiSDR W/F), "demo" (synthetic), "off" (analyser switched off)
    receiver: str = ""           # name/address of the receiver for "real"
    message: str = ""            # why there is no real spectrum (shown to the user), "" otherwise
    receiver_kind: str = "kiwisdr"   # one of RECEIVER_KINDS for "real" (v0.0.7)

    @property
    def calibrated(self) -> bool:
        """KiwiSDR sends calibrated dBm; OpenWebRX levels are dB relative to its own full scale."""
        return self.receiver_kind == "kiwisdr"

    @property
    def unit(self) -> str:
        return "dBm" if self.calibrated else "dB"


# ---------------------------------------------------------------- real receivers (v0.0.2)

LIVE_STATION_ID = "sdr-live"        # map marker of the receiver Linux Waves is connected to
RECEIVER_MODES = ("AM", "AMN", "USB", "LSB", "CW", "FM", "WFM")   # WFM: OpenWebRX only (v0.0.6)
RECEIVER_KINDS = ("kiwisdr", "openwebrx", "websdr", "usb")      # usb: the user's own receiver
MAX_RECEIVER_KHZ = 6_000_000.0      # 6 GHz: upper end of what web receivers (RTL-SDR, SDRplay…) cover


class ReceiverStatus(str, Enum):
    DISCONNECTED = "disconnected"
    CHECKING = "checking"        # reading the receiver's public status page
    CONNECTING = "connecting"
    CONNECTED = "connected"      # audio stream open
    BUSY = "busy"                # all receiver channels in use
    ERROR = "error"


@dataclass(frozen=True)
class ReceiverBand:
    """One band ("profile") an OpenWebRX receiver can be switched to. Its tuner covers one band at a time."""
    id: str = ""                 # "sdr|profile" as the receiver names it; "" until the receiver sent it
    name: str = ""
    start_hz: float = 0.0
    stop_hz: float = 0.0

    def covers(self, hz: float) -> bool:
        return self.start_hz <= hz <= self.stop_hz


@dataclass(frozen=True)
class ReceiverInfo:
    """What the receiver says about itself (KiwiSDR /status, OpenWebRX /status.json)."""
    name: str = ""
    location: str = ""
    users: int = 0
    users_max: int = 0
    min_hz: float = 0.0
    max_hz: float = 30_000_000.0
    lat: float | None = None
    lon: float | None = None
    antenna: str = ""
    version: str = ""
    available: bool = True       # False: offline or all channels taken
    kind: str = "kiwisdr"        # one of RECEIVER_KINDS
    bands: tuple[ReceiverBand, ...] = ()   # OpenWebRX: the bands its owner set up (empty: not known yet)

    @property
    def users_known(self) -> bool:
        return self.users_max > 0

    @property
    def full(self) -> bool:
        return self.users_max > 0 and self.users >= self.users_max


@dataclass(frozen=True)
class ReceiverState:
    status: ReceiverStatus = ReceiverStatus.DISCONNECTED
    address: str = ""
    message: str = ""            # already translated, for the status line
    frequency_khz: float = 0.0
    mode: str = "AM"
    rssi_dbm: float | None = None
    sample_rate: float = 0.0
    info: ReceiverInfo | None = None
    rssi_db: float | None = None     # OpenWebRX: signal level in dB relative to its full scale (not dBm)
    band_id: str = ""                # OpenWebRX: the band its tuner is on now (shared by all listeners)
    band_name: str = ""
    band_lo_hz: float = 0.0          # what can be tuned without switching the band
    band_hi_hz: float = 0.0
    bookmarks: tuple[tuple[float, str, str], ...] = ()   # OpenWebRX: (hz, name, mode) its owner saved in this band
    band_refused: bool = False       # OpenWebRX: the tuner is locked, the asked band was not switched on


@dataclass(frozen=True)
class AudioLevel:
    source: str                  # "playback" | "mic"
    level: float                 # 0..1 for the meters


@dataclass(frozen=True)
class PublicReceiver:
    """One entry of the public KiwiSDR list (as published by the receivers themselves)."""
    address: str                 # host:port, as typed into the receiver panel
    info: ReceiverInfo
    hardware: str = ""

    @property
    def free(self) -> int:
        return max(0, self.info.users_max - self.info.users)

    @property
    def connectable(self) -> bool:
        """Linux Waves can play it, and it is not known to be full (OpenWebRX lists give no user counts)."""
        if self.info.kind == "websdr":
            return False
        return self.free > 0 or not self.info.users_known


@dataclass(frozen=True)
class Directory:
    receivers: tuple[PublicReceiver, ...] = ()
    fetched_at: float = 0.0      # unix time of the download
    source: str = ""
    from_cache: bool = False


# ---------------------------------------------------------------- WORLD PTT over Mumble (v0.0.3)
DEFAULT_MUMBLE_PORT = 64738
DEFAULT_FRN_PORT = 10024


class Community(str, Enum):
    """Who a server is for. CB, PMR and amateur radio are different services with different rules."""
    CB = "cb"            # citizens band 27 MHz, licence-free
    PMR = "pmr"          # PMR446, licence-free walkie-talkies
    HAM = "ham"          # amateur radio, needs a licence to transmit
    GENERAL = "general"  # not about radio, or open to everyone


class Region(str, Enum):
    POLAND = "poland"
    EUROPE = "europe"
    WORLD = "world"
    PRIVATE = "private"


class Protocol(str, Enum):
    MUMBLE = "mumble"    # Linux Waves connects
    FRN = "frn"          # Free Radio Network: shown for information, Linux Waves cannot connect (yet)


@dataclass(frozen=True)
class ServerCategory:
    """A logical place in the catalogue. Not a claim that a server of that kind exists."""
    id: str
    region: Region
    title: str           # English, translated in the UI
    community: Community | None = None


SERVER_CATEGORIES: tuple[ServerCategory, ...] = (
    ServerCategory("pl-cb", Region.POLAND, "POLISH CB RADIO", Community.CB),
    ServerCategory("pl-chat", Region.POLAND, "POLISH RADIO CHAT"),
    ServerCategory("pl-ham", Region.POLAND, "POLISH HAM RADIO", Community.HAM),
    ServerCategory("pl-dx", Region.POLAND, "POLISH DX", Community.HAM),
    ServerCategory("pl-general", Region.POLAND, "POLISH GENERAL", Community.GENERAL),
    ServerCategory("eu-cb", Region.EUROPE, "EUROPE CB", Community.CB),
    ServerCategory("eu-dx", Region.EUROPE, "EUROPE DX", Community.HAM),
    ServerCategory("eu-chat", Region.EUROPE, "EUROPE RADIO CHAT"),
    ServerCategory("world-01", Region.WORLD, "WORLD 01"),
    ServerCategory("world-dx", Region.WORLD, "WORLD DX", Community.HAM),
    ServerCategory("world-chat", Region.WORLD, "INTERNATIONAL RADIO CHAT"),
    ServerCategory("my-group", Region.PRIVATE, "MY GROUP"),
    ServerCategory("family", Region.PRIVATE, "FAMILY RADIO"),
    ServerCategory("private", Region.PRIVATE, "PRIVATE STATIONS"),
)
CATEGORY_BY_ID = {c.id: c for c in SERVER_CATEGORIES}
DEFAULT_USER_CATEGORY = "private"


@dataclass(frozen=True)
class VoiceServer:
    """A voice server (Mumble, or an FRN server and net): built in (checked by hand) or added by the user."""
    host: str
    port: int = DEFAULT_MUMBLE_PORT
    name: str = ""
    description: str = ""
    country: str = ""            # ISO 3166-1 alpha-2, "" when unknown
    tags: tuple[str, ...] = ()
    builtin: bool = False
    lat: float | None = None     # approximate (operator's city), for the map; None = not drawn
    lon: float | None = None
    city: str = ""
    category: str = DEFAULT_USER_CATEGORY   # ServerCategory.id
    community: Community = Community.GENERAL
    language: str = ""           # ISO 639-1 of the people there, "" when unknown
    protocol: Protocol = Protocol.MUMBLE
    source: str = ""             # where the address comes from (URL), for the user to check
    rf_linked: bool = False      # rooms are relayed to real radio gateways: speech may go on air
    public: bool = True          # False: added by the user (private/password servers)
    net: str = ""                # FRN only: the net (room) to log in to, e.g. "C B"

    @property
    def address(self) -> str:
        return f"{self.host}:{self.port}"

    @property
    def connectable(self) -> bool:
        """Mumble: always. FRN: when the net is known (the login needs it, plus the user's FRN account)."""
        return self.protocol is Protocol.MUMBLE or (self.protocol is Protocol.FRN and bool(self.net))

    @property
    def needs_account(self) -> bool:
        return self.protocol is Protocol.FRN

    @property
    def region(self) -> Region:
        cat = CATEGORY_BY_ID.get(self.category)
        return cat.region if cat is not None else Region.PRIVATE

    @property
    def title(self) -> str:
        return self.name or self.host


@dataclass(frozen=True)
class ServerStatus:
    """Answer to the Mumble UDP ping (what the official client shows in its server list)."""
    address: str
    online: bool
    users: int = 0
    max_users: int = 0
    ping_ms: int = 0
    version: str = ""


class PttLink(str, Enum):
    DEMO = "demo"                # simulated channels, nothing leaves the computer
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"


@dataclass(frozen=True)
class PttState:
    link: PttLink = PttLink.DEMO
    server: VoiceServer | None = None
    username: str = ""
    channel: str = ""            # name of the channel we are in
    users_online: int = 0        # on the whole server
    error: str = ""
    self_signed: bool = False    # certificate pinned on first use instead of a public CA
    welcome: str = ""            # server's welcome text (HTML stripped)
    talking: tuple[str, ...] = ()   # names of users currently speaking
