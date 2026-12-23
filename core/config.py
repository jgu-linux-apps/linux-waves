"""User settings in ~/.config/linux-waves/settings.json (atomic write, tolerant read)."""
from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

log = logging.getLogger(__name__)

THEMES = ("dark", "light", "system")


@dataclass
class Settings:
    theme: str = "dark"            # Aurora Dark by default, independent of GNOME
    language: str = "system"       # system | pl | en (applied at start-up)
    sdr_address: str = ""          # last receiver (KiwiSDR or OpenWebRX) typed by the user (never discovered automatically)
    sdr_frequency_khz: float = 7145.0
    sdr_mode: str = "AM"
    map_live_data: bool = True              # map shows real voice servers + KiwiSDR (downloads at start-up)
    analyzer_enabled: bool = True           # spectrum/waterfall; real data from a connected KiwiSDR
    spec_db_top: float = -30.0              # display range of the analyser (dBm) for real data
    spec_db_bottom: float = -125.0
    spec_contrast: float = 1.0              # waterfall gamma: <1 brighter weak signals, >1 darker
    mic_monitor: bool = False                # live microphone level (read only), off until the user enables it
    dock_icon_follows_theme: bool = True     # light/dark launcher icon, updated only while running
    last_channel: str = "world-01"
    ptt_username: str = ""         # name shown on Mumble servers; generated (LW-1234) on first connect
    ptt_server: str = ""           # host:port of the last Mumble server (never connected to automatically)
    rf_bridge_ack: list = field(default_factory=list)   # host:port of radio-linked servers the user accepted
    home_place: str = ""           # v0.0.6: "where you are" for nearby receivers (a city the user picked)
    home_lat: float | None = None
    home_lon: float | None = None
    listen_notice_ack: bool = False  # v0.0.6: user read the note on listening to non-public radio (OpenWebRX)
    air_follow: bool = True          # v0.0.8: airports: hop to the frequency somebody is talking on
    antenna_place: str = ""          # the user's own USB receiver: where its antenna stands (not the place under "Near")
    antenna_lat: float | None = None
    antenna_lon: float | None = None
    usb_use: bool = True             # play from it where it stands; off: only receivers on the internet
    usb_device: int = 0              # which one, when several are plugged in
    usb_gain: int = -1               # tenths of dB, -1: automatic
    usb_ppm: int = 0                 # frequency correction, parts per million
    sdr_advanced: bool = False       # v0.0.6: manual receiver controls unfolded
    tune_step_hz: int = 1000         # v0.0.6: tuning dial step
    scan_sensitivity: str = "medium"  # v0.0.6: scan stops at a signal this far above the noise (low/medium/high)
    sdr_list_height: int = 0         # v0.0.9: height of the receiver panel the user dragged (0 = as tall as fits)
    sdr_spectrum_big: bool = False   # v0.0.9: WORLD SDR shows a low spectrum strip until it is enlarged
    frn_email: str = ""            # FRN account (the password is kept only in the GNOME keyring)
    frn_callsign: str = ""
    frn_name: str = ""
    frn_country: str = "Poland"
    frn_city: str = ""
    mic_level: int = 70
    speaker_level: int = 80
    noise_gate: bool = True
    echo_cancel: bool = True
    receiver_hush: bool = True       # v0.0.9-2: hiss between calls on a web receiver is played quieter
    demo_content: bool = False       # v0.0.12: the made-up channels, people and spectrum of the first versions
    update_check: bool = True        # v0.0.12: ask GitHub once a day whether there is a newer release
    update_asked_at: float = 0.0     # when it was last asked (Unix time)
    update_version: str = ""         # the latest release it named
    window_width: int = 1560
    window_height: int = 900
    window_maximized: bool = False

    def sanitized(self) -> "Settings":
        if self.theme not in THEMES:
            self.theme = "dark"
        if self.language not in ("system", "pl", "en"):
            self.language = "system"
        self.sdr_frequency_khz = max(0.0, min(6_000_000.0, float(self.sdr_frequency_khz)))
        if self.sdr_mode not in ("AM", "AMN", "USB", "LSB", "CW", "FM", "WFM"):
            self.sdr_mode = "AM"
        self.ptt_username = str(self.ptt_username).strip()[:64]
        if self.scan_sensitivity not in ("low", "medium", "high"):
            self.scan_sensitivity = "medium"
        if self.tune_step_hz not in (100, 1000, 5000, 9000, 10000, 12500, 25000, 100000):
            self.tune_step_hz = 1000
        try:
            self.sdr_list_height = max(0, min(4000, int(self.sdr_list_height)))
        except (TypeError, ValueError):
            self.sdr_list_height = 0
        self._sanitize_place("home")
        self._sanitize_place("antenna")
        for name, lo, hi, default in (("usb_device", 0, 31, 0), ("usb_gain", -1, 600, -1), ("usb_ppm", -200, 200, 0)):
            try:
                setattr(self, name, max(lo, min(hi, int(getattr(self, name)))))
            except (TypeError, ValueError):
                setattr(self, name, default)
        for name, limit in (("frn_email", 120), ("frn_callsign", 20), ("frn_name", 40), ("frn_country", 60),
                            ("frn_city", 80)):
            setattr(self, name, str(getattr(self, name) or "").replace("\n", " ").strip()[:limit])
        acks = self.rf_bridge_ack if isinstance(self.rf_bridge_ack, list) else []
        self.rf_bridge_ack = list(dict.fromkeys(str(a)[:300] for a in acks if isinstance(a, str) and a))[:100]
        try:
            top, bottom = float(self.spec_db_top), float(self.spec_db_bottom)
            contrast = float(self.spec_contrast)
        except (TypeError, ValueError):
            top, bottom, contrast = -30.0, -125.0, 1.0
        top, bottom = max(-80.0, min(0.0, top)), max(-160.0, min(-40.0, bottom))
        if top - bottom < 20:
            top, bottom = -30.0, -125.0
        self.spec_db_top, self.spec_db_bottom = top, bottom
        self.spec_contrast = max(0.4, min(2.5, contrast))
        try:
            self.update_asked_at = max(0.0, float(self.update_asked_at))
        except (TypeError, ValueError):
            self.update_asked_at = 0.0
        self.update_version = str(self.update_version or "")[:30]
        self.mic_level = max(0, min(100, int(self.mic_level)))
        self.speaker_level = max(0, min(100, int(self.speaker_level)))
        self.window_width = max(1000, min(8000, int(self.window_width)))
        self.window_height = max(640, min(5000, int(self.window_height)))
        return self

    def _sanitize_place(self, which: str) -> None:
        """home_place/lat/lon or antenna_place/lat/lon: all three, or none."""
        try:
            lat, lon = float(getattr(self, f"{which}_lat")), float(getattr(self, f"{which}_lon"))
            ok = -90 <= lat <= 90 and -180 <= lon <= 180
        except (TypeError, ValueError):
            ok = False
        name = str(getattr(self, f"{which}_place") or "").replace("\n", " ").strip()[:80]
        for field_name, value in (("place", name if ok else ""), ("lat", lat if ok else None), ("lon", lon if ok else None)):
            setattr(self, f"{which}_{field_name}", value)


class SettingsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> Settings:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return Settings()
        except (OSError, ValueError) as exc:
            log.warning("Settings unreadable (%s), using defaults", exc)
            return Settings()
        if not isinstance(raw, dict):
            return Settings()
        known = {f.name for f in fields(Settings)}
        try:
            return Settings(**{k: v for k, v in raw.items() if k in known}).sanitized()
        except (TypeError, ValueError) as exc:
            log.warning("Settings invalid (%s), using defaults", exc)
            return Settings()

    def save(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".settings-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(asdict(settings), f, indent=2)
            os.replace(tmp, self.path)
        except OSError:
            log.exception("Could not save settings")
            try:
                os.unlink(tmp)
            except OSError:
                pass
