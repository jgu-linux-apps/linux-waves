"""Dependency container. Everything the window needs is created here and passed in explicitly, so tests can
build a context with fakes (in-memory settings, manual scheduler, no async thread)."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from modules import updates
from core.asyncrunner import AsyncRunner
from core.config import Settings, SettingsStore
from core.contracts import AudioSink, PTTBackend, ReceiverBackend, SDRBackend
from core.events import EventBus, Topic
from core.models import (CATEGORY_BY_ID, DEFAULT_USER_CATEGORY, SpectrumSource, AudioLevel, AudioSettings, Link, PttLink, PttState, ReceiverState, ReceiverStatus,
                         Station, VoiceServer)
from core.userdata import SavedReceiver, SavedServer, UserData, UserDataStore
from core.radio import RadioController
from modules.world_sdr import rtlsdr, usb
from modules.world_ptt import demo_data
from modules.world_ptt.channels import ChannelService

log = logging.getLogger(__name__)


@dataclass
class AppContext:
    bus: EventBus
    settings: Settings
    store: SettingsStore | None
    radio: RadioController
    channels: ChannelService
    ptt_backend: PTTBackend
    sdr_backend: SDRBackend
    runner: AsyncRunner | None
    theme: Any = None                      # ui.theme.ThemeManager (set by the app, needs a display)
    stations: list[Station] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    audio: AudioSettings = field(default_factory=AudioSettings)
    userdata: UserData = field(default_factory=UserData)
    userdata_store: UserDataStore | None = None
    receiver: ReceiverBackend | None = None        # real KiwiSDR (v0.0.2)
    playback: AudioSink | None = None
    mic: Any = None                                # GstMicMonitor (AudioBackend) or None
    receiver_state: ReceiverState = field(default_factory=ReceiverState)
    directory_service: Any = None                  # DirectoryService (public KiwiSDR list, on request)
    usb_scan: Callable[[], tuple] | None = None    # the user's own USB receivers plugged in now; None: do not look
    usb_devices: tuple = ()                        # what it said last (rtlsdr.UsbDevice)
    usb_problem: str = ""                          # why a plugged-in one cannot be used (rtlsdr.LIBRARY) or ""
    directory: Any = None                          # last loaded core.models.Directory
    _sdr_future: Any = None
    voice_playback: Any = None                     # GstPlayback for Mumble voice (48 kHz)
    live_ptt: Any = None                           # the active real voice session (Mumble or FRN) or None
    live_mumble: Any = None                        # app.ptt_live.LivePTT
    live_frn: Any = None                           # app.frn_live.LiveFRN (v0.0.6)
    keyring: Any = None                            # app.credentials.KeyringStore (FRN password)
    ptt_state: PttState = field(default_factory=PttState)
    _sdr_wanted: bool = False
    _channel_id: str | None = None
    _ptt_connecting: Any = None
    server_status: dict = field(default_factory=dict)   # address -> ServerStatus (last ping)
    spectrum_source: SpectrumSource = field(default_factory=SpectrumSource)
    _directory_waiters: list | None = None         # callbacks of a list download that is running

    # ---------------------------------------------------------------- start / stop
    def start(self) -> None:
        """Load demo content through the backends (async, off the GTK thread) and start the spectrum."""
        self.audio = AudioSettings(self.settings.mic_level, self.settings.speaker_level,
                                   self.settings.noise_gate, self.settings.echo_cancel)
        for sink in (self.playback, self.voice_playback):
            if sink is not None:
                sink.set_volume(self.audio.speaker_level / 100)
        self.channels.set_channels(demo_data.CHANNELS)      # instant first paint; refreshed below
        self.channels.set_users(demo_data.USERS)
        self.stations = list(demo_data.STATIONS)
        self.links = list(demo_data.LINKS)
        self.channels.select(self.settings.last_channel) or self.channels.select("world-01")
        self._channel_id = self.channels.current.id if self.channels.current else None
        self.spectrum_source = SpectrumSource("demo" if self.settings.analyzer_enabled else "off")
        self.bus.subscribe(Topic.CHANNEL_SELECTED, self._on_channel)
        self.bus.subscribe(Topic.RECEIVER_STATE, self._on_receiver_state)
        self.bus.subscribe(Topic.PTT_STATE, self._on_ptt_state)
        if self.settings.mic_monitor:
            self.set_mic_monitor(True)
        if self.runner is None:
            return
        self.runner.submit(self._load_ptt(), on_done=self._ptt_loaded,
                           on_error=lambda e: log.error("Demo PTT backend failed: %s", e))
        self._sdr_future = self.runner.submit(self._pump_sdr(),
                                              on_error=lambda e: log.error("Demo SDR stopped: %s", e))

    async def _load_ptt(self):
        await self.ptt_backend.connect()
        channels = await self.ptt_backend.list_channels()
        current = self.channels.current.id if self.channels.current else "world-01"
        users = await self.ptt_backend.join(current)
        return channels, users

    def _ptt_loaded(self, result) -> None:
        channels, users = result
        self.channels.set_channels(channels)
        self.channels.set_users(users)

    async def _pump_sdr(self) -> None:
        await self.sdr_backend.open()
        async for frame in self.sdr_backend.frames():
            # demo frames only when the analyser is on and no real receiver feeds it
            if self.spectrum_source.kind == "demo":
                self.bus.publish(Topic.SPECTRUM_FRAME, frame)    # dispatcher moves it to the GTK thread

    # ---------------------------------------------------------------- analyser source (v0.0.5)
    def receiver_spectrum(self, frame, message: str) -> None:
        """Called by the KiwiSDR adapter on the async thread: a real row, or None with the reason."""
        if frame is not None:
            rx_kind = self._receiver_kind()
            if self.spectrum_source.kind != "real" or self.spectrum_source.receiver_kind != rx_kind:
                st = self.receiver_state
                name = (st.info.name if st.info and st.info.name else st.address) if st else ""
                self._set_spectrum_source(SpectrumSource("real", name, receiver_kind=rx_kind))
            self.bus.publish(Topic.SPECTRUM_FRAME, frame)
        else:
            kind = "demo" if self.settings.analyzer_enabled else "off"
            self._set_spectrum_source(SpectrumSource(kind, "", message))

    def _receiver_kind(self) -> str:
        """Which kind of receiver feeds the analyser: decides the label and dBm (KiwiSDR) vs dB (OpenWebRX)."""
        kind = getattr(self.receiver, "kind", "")      # the router knows which adapter is active right now
        if isinstance(kind, str) and kind:
            return kind
        st = self.receiver_state
        if st is not None and st.info is not None and st.info.kind:
            return st.info.kind
        return "kiwisdr"

    # ---------------------------------------------------------------- newer release on GitHub (v0.0.12)
    def newer_version(self) -> str:
        """The release to tell the user about, "" when this one is the latest known."""
        v = self.settings.update_version
        return v if self.settings.update_check and updates.is_newer(v) else ""

    def check_update_daily(self) -> None:
        age = time.time() - self.settings.update_asked_at
        if self.settings.update_check and not 0 <= age < updates.ASK_AGAIN_S:
            self.check_update()

    def check_update(self, done: Callable[[str | None], None] | None = None) -> None:
        """Ask now; ``done`` gets the latest number, or None when GitHub could not be asked."""
        if self.runner is None:
            return

        def answered(version: str) -> None:
            self.settings.update_asked_at, self.settings.update_version = time.time(), version
            self.save_settings()
            self.bus.publish(Topic.UPDATE, version)
            if done is not None:
                done(version)

        def failed(exc: BaseException) -> None:
            log.info("No answer about a newer version: %s", exc)       # tried again at the next start
            if done is not None:
                done(None)
        self.runner.submit(updates.latest(), on_done=answered, on_error=failed)

    def _set_spectrum_source(self, src: SpectrumSource) -> None:
        self.spectrum_source = src             # read by the async pump; a plain attribute swap
        self.bus.publish(Topic.SPECTRUM_SOURCE, src)

    def set_analyzer(self, on: bool) -> None:
        self.settings.analyzer_enabled = on
        self.save_settings()
        if self.spectrum_source.kind != "real" or not on:
            self._set_spectrum_source(SpectrumSource("demo" if on else "off", "",
                                                     "" if on else self.spectrum_source.message))
        if self.receiver is not None and self.runner is not None and hasattr(self.receiver, "set_spectrum"):
            self.runner.submit(self.receiver.set_spectrum(on), on_error=lambda e: log.info("analyser: %s", e))

    def set_spectrum_range(self, top: float, bottom: float, contrast: float) -> None:
        self.settings.spec_db_top, self.settings.spec_db_bottom = top, bottom
        self.settings.spec_contrast = contrast
        self.settings.sanitized()
        self.save_settings()

    def spectrum_tune(self, hz: float) -> None:
        """Click in the analyser: tunes the real receiver when it feeds the analyser, else the demo marker."""
        if self.spectrum_source.kind == "real" and self.receiver_state is not None:
            self.sdr_tune(round(hz / 100) / 10, self.receiver_state.mode)
        else:
            self.tune(hz)

    def shutdown(self) -> None:
        self.radio.force_release()
        if self.live_ptt is not None and self.runner is not None:
            try:          # leave the voice server cleanly (and close the microphone) before the thread stops
                self.runner.submit(self.live_ptt.disconnect(publish=False)).result(4)
            except Exception as exc:
                log.warning("voice server disconnect at shutdown: %s", exc)
        if self.mic is not None:
            self.mic.stop_sync()
        if self.runner is not None and self.receiver is not None:
            try:          # disconnect the receiver cleanly before the async thread stops
                self.runner.submit(self.receiver.close()).result(4)
            except Exception as exc:
                log.warning("receiver close at shutdown: %s", exc)
        if self.playback is not None:
            self.playback.stop()
        self.save_userdata()
        if self.runner is not None:
            if self._sdr_future is not None:
                self._sdr_future.cancel()
            self.runner.submit(self.sdr_backend.close())
            self.runner.submit(self.ptt_backend.disconnect())
            self.runner.stop()
        self.save_settings()

    # ---------------------------------------------------------------- actions used by the UI
    def _on_channel(self, channel) -> None:
        same = channel.id == self._channel_id
        self._channel_id = channel.id
        live = self.live_ptt
        if live is not None and live.connected and channel.id.startswith(("mumble:", "frn:")):
            if same or channel.id == live.current_channel_key():
                return                       # roster refresh of the channel we are in: keep talking
            if channel.id.startswith("frn:"):
                return                       # one net per FRN connection: nothing else to join
            self.radio.force_release()
            from app.ptt_live import parse_channel_key
            parsed = parse_channel_key(channel.id)
            if parsed is not None and self.runner is not None:
                self.runner.submit(live.join(parsed[1]), on_error=lambda e: log.warning("join failed: %s", e))
            return
        if same:
            return
        self.radio.force_release()           # switching channel never leaves TX keyed
        self.settings.last_channel = channel.id
        if self.runner is not None:
            self.runner.submit(self.ptt_backend.join(channel.id), on_done=self.channels.set_users,
                               on_error=lambda e: log.warning("join failed: %s", e))

    def tune(self, hz: float) -> None:
        if self.runner is not None:
            mode = getattr(self.sdr_backend, "mode", "FM")
            self.runner.submit(self.sdr_backend.tune(hz, mode), on_error=lambda e: log.info("tune: %s", e))

    def set_mode(self, mode: str) -> None:
        self.bus.publish(Topic.SDR_MODE, mode)
        if self.runner is not None and hasattr(self.sdr_backend, "gen"):
            self.runner.submit(self.sdr_backend.tune(self.sdr_backend.gen.marker_hz, mode))

    def set_audio(self, audio: AudioSettings) -> None:
        self.audio = audio
        for sink in (self.playback, self.voice_playback):
            if sink is not None:
                sink.set_volume(audio.speaker_level / 100)        # the app's own streams, not the mixer
        if self.live_ptt is not None:
            self.live_ptt.set_audio(noise_suppression=audio.noise_gate, echo_cancel=audio.echo_cancel,
                                    mic_level=audio.mic_level)
        s = self.settings
        s.mic_level, s.speaker_level = audio.mic_level, audio.speaker_level
        s.noise_gate, s.echo_cancel = audio.noise_gate, audio.echo_cancel
        s.receiver_hush = audio.receiver_hush
        if hasattr(self.playback, "hush"):
            self.playback.enabled = audio.receiver_hush
        self.bus.publish(Topic.AUDIO_SETTINGS, audio)

    def set_theme(self, choice: str) -> None:
        self.settings.theme = choice
        if self.theme is not None:
            self.theme.apply(choice)
        self.save_settings()

    def save_settings(self) -> None:
        if self.store is not None:
            self.store.save(self.settings)

    def save_userdata(self) -> None:
        if self.userdata_store is not None:
            self.userdata_store.save(self.userdata)

    # ---------------------------------------------------------------- favourites
    def toggle_favorite(self, channel_id: str) -> bool:
        state = self.channels.toggle_favorite(channel_id)
        self.save_userdata()
        return state

    # ---------------------------------------------------------------- real receiver (KiwiSDR)
    def receiver_state_changed(self, state: ReceiverState) -> None:
        """Called by the receiver on its own thread; the bus moves it to the GTK thread."""
        self.bus.publish(Topic.RECEIVER_STATE, state)

    def _on_receiver_state(self, state: ReceiverState) -> None:
        self.receiver_state = state
        if state.status is ReceiverStatus.CONNECTED:
            saved = self.userdata.receiver(state.address)
            if saved is not None:
                saved.frequency_khz, saved.mode = state.frequency_khz, state.mode
                if state.info and state.info.name:
                    saved.name = state.info.name

    def sdr_connect(self, address: str, frequency_khz: float, mode: str) -> None:
        self.settings.sdr_address = address.strip()
        self.settings.sdr_frequency_khz, self.settings.sdr_mode = frequency_khz, mode
        if self.receiver is None or self.runner is None:
            return
        joining = self._ptt_connecting is not None and not self._ptt_connecting.done()
        if joining or self.ptt_state.link in (PttLink.CONNECTED, PttLink.CONNECTING):
            self.ptt_disconnect()            # one source at a time: a conversation and a receiver never overlap
        self._sdr_wanted = True              # its state arrives later; a voice server clicked before that must know
        self.runner.submit(self.receiver.open(address, frequency_khz, mode),
                           on_error=lambda e: log.error("receiver open failed: %s", e))

    def sdr_disconnect(self) -> None:
        self._sdr_wanted = False
        if self.receiver is not None and self.runner is not None:
            self.runner.submit(self.receiver.close(), on_error=lambda e: log.warning("close: %s", e))

    def _stop_receiver(self) -> None:
        """A voice server is about to be joined: the web receiver goes quiet first."""
        if self._sdr_wanted or self.receiver_state.status in (ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING,
                                                              ReceiverStatus.CONNECTED):
            self.sdr_disconnect()

    def sdr_tune(self, frequency_khz: float, mode: str, on_error=None) -> None:
        self.settings.sdr_frequency_khz, self.settings.sdr_mode = frequency_khz, mode
        if self.receiver is not None and self.runner is not None:
            self.runner.submit(self.receiver.tune(frequency_khz, mode),
                               on_error=on_error or (lambda e: log.info("tune: %s", e)))

    def save_receiver(self, address: str, name: str = "") -> SavedReceiver:
        rx = SavedReceiver(address=address, name=name, frequency_khz=self.settings.sdr_frequency_khz,
                           mode=self.settings.sdr_mode)
        self.userdata.save_receiver(rx)
        self.save_userdata()
        return rx

    def forget_receiver(self, address: str) -> None:
        if self.userdata.remove_receiver(address):
            self.save_userdata()

    # ---------------------------------------------------------------- the user's own USB receiver
    def look_for_usb(self) -> None:
        """Has a USB receiver been plugged in or out? Reads a few small files; opens nothing."""
        if self.usb_scan is None:
            return
        found = self.usb_scan()
        problem = rtlsdr.LIBRARY if found and not rtlsdr.available() else ""
        if (found, problem) != (self.usb_devices, self.usb_problem):
            log.info("USB receivers: %s %s", ", ".join(d.title for d in found) or "none", problem)
            self.usb_devices, self.usb_problem = found, problem
            self.bus.publish(Topic.USB_DEVICES, found)

    def usb_options(self) -> usb.UsbOptions:
        s = self.settings
        return usb.UsbOptions(None if s.usb_gain < 0 else s.usb_gain, s.usb_ppm, s.antenna_place, s.antenna_lat, s.antenna_lon)

    @property
    def usb_ready(self) -> bool:
        return bool(self.usb_devices) and not self.usb_problem

    def antenna(self, home: tuple[float, float] | None):
        """The user's own antenna as a receiver (PublicReceiver), when it can hear the surroundings of ``home``."""
        if not (self.usb_ready and self.settings.usb_use):
            return None
        return usb.antenna_receiver(min(self.settings.usb_device, len(self.usb_devices) - 1), self.usb_options(), home)

    def set_antenna_place(self, name: str, lat: float, lon: float) -> None:
        s = self.settings
        s.antenna_place, s.antenna_lat, s.antenna_lon = name, lat, lon
        self.usb_changed()

    def usb_changed(self) -> None:
        """A setting of the USB receiver changed: keep it, use it at once, and let the pages show it."""
        self.save_settings()
        if self.runner is not None and hasattr(self.receiver, "apply_usb_options"):
            self.runner.submit(self.receiver.apply_usb_options(), on_error=lambda e: log.warning("USB receiver: %s", e))
        self.bus.publish(Topic.USB_DEVICES, self.usb_devices)

    # ---------------------------------------------------------------- public receiver list
    def load_directory(self, on_done, on_error, force: bool = False) -> bool:
        """Download (or reuse the cached) public KiwiSDR list. Only called after a user action."""
        if self.directory_service is None or self.runner is None:
            return False
        if self._directory_waiters is not None and not force:
            self._directory_waiters.append((on_done, on_error))      # one download, however many ask for it
            return True
        waiters = self._directory_waiters = [(on_done, on_error)]

        def finish(which: int, value) -> None:
            if self._directory_waiters is waiters:
                self._directory_waiters = None
            for callbacks in waiters:
                callbacks[which](value)

        def done(d) -> None:
            self.directory = d
            self.bus.publish(Topic.DIRECTORY_LOADED, d)
            finish(0, d)
        self.runner.submit(self.directory_service.load(force), on_done=done, on_error=lambda e: finish(1, e))
        return True

    # ---------------------------------------------------------------- WORLD PTT over Mumble
    def voice_servers(self) -> list[VoiceServer]:
        """Built-in servers first, then the ones the user added (no duplicates)."""
        from modules.world_ptt.servers import BUILTIN_SERVERS
        out = list(BUILTIN_SERVERS)
        seen = {s.address for s in out}
        for saved in self.userdata.servers:
            cat = saved.category if saved.category in CATEGORY_BY_ID else DEFAULT_USER_CATEGORY
            srv = VoiceServer(saved.host, saved.port, saved.name, category=cat, public=False)
            if srv.address not in seen:
                seen.add(srv.address)
                out.append(srv)
        return out

    def ensure_username(self) -> str:
        if not self.settings.ptt_username:
            import random
            self.settings.ptt_username = f"LW-{random.randint(1000, 9999)}"
            self.save_settings()
        return self.settings.ptt_username

    def ptt_ping(self, servers: list[VoiceServer], on_done) -> bool:
        """UDP ping of the given servers only (the finder's / map's list)."""
        if self.runner is None:
            return False
        from modules.world_ptt.servers import ping_all

        def done(status) -> None:
            self.server_status.update(status)
            self.bus.publish(Topic.SERVERS_STATUS, dict(self.server_status))
            on_done(status)
        self.runner.submit(ping_all(servers), on_done=done,
                           on_error=lambda e: log.warning("server ping failed: %s", e))
        return True

    # ---------------------------------------------------------------- live map data
    def demo(self) -> bool:
        """The made-up channels, people and spectrum: only when asked for in Settings, or without any network."""
        return self.settings.demo_content or self.runner is None

    def map_live(self) -> bool:
        """Real data on the map (voice servers, KiwiSDR receivers) instead of the demo stations."""
        return bool(self.settings.map_live_data) and self.runner is not None

    def refresh_map_data(self, force: bool = False) -> bool:
        """Ping the voice servers on the list and load the public KiwiSDR list (cached 30 min)."""
        if not self.map_live():
            return False
        self.ptt_ping(self.voice_servers(), lambda _s: None)
        self.load_directory(lambda _d: None, lambda e: log.info("receiver list: %s", e), force=force)
        return True

    def _use_session(self, live) -> None:
        """Switch the active voice session (Mumble <-> FRN); the other one is closed first."""
        current = self.live_ptt
        if current is not None and current is not live and self.runner is not None:
            self.radio.force_release()
            self.runner.submit(current.disconnect(), on_error=lambda e: log.warning("disconnect: %s", e))
        self.live_ptt = live

    def ptt_connect(self, server: VoiceServer, username: str, password: str = "", *, remember: bool = False,
                    on_error=None) -> bool:
        if server.needs_account:             # FRN: through frn_connect, with the user's FRN account
            return False
        if self.live_mumble is None and self.live_ptt is not None and self.live_ptt is not self.live_frn:
            self.live_mumble = self.live_ptt
        if self.live_mumble is None or self.runner is None or not server.connectable:
            return False
        self._stop_receiver()
        self._use_session(self.live_mumble)
        name = username.strip()[:64] or self.ensure_username()
        self.settings.ptt_username = name
        self.settings.ptt_server = server.address
        if remember and not server.builtin:
            self.userdata.save_server(SavedServer(server.host, server.port, server.name, server.category))
        self.save_settings()
        self.save_userdata()
        self.radio.force_release()
        self.live_ptt.set_audio(noise_suppression=self.audio.noise_gate, echo_cancel=self.audio.echo_cancel,
                                mic_level=self.audio.mic_level)
        self._ptt_connecting = self.runner.submit(self.live_ptt.connect(server, name, password),
                                                  on_error=on_error or (lambda e: log.info("voice server: %s", e)))
        return True

    # ------------------------------------------------------------------ FRN (v0.0.6)
    FRN_KEYRING = "FRN"

    def frn_account(self, password: str = ""):
        from modules.world_ptt.frn_proto import FrnAccount
        st = self.settings
        if not password and self.keyring is not None and st.frn_email:
            password = self.keyring.lookup(self.FRN_KEYRING, st.frn_email)
        return FrnAccount(st.frn_email, password, st.frn_callsign, st.frn_name, st.frn_country, st.frn_city)

    def save_frn_account(self, account, *, remember_password: bool) -> bool:
        """Keep the account details in the settings; the password only in the keyring (or nowhere)."""
        st = self.settings
        if st.frn_email and st.frn_email != account.email and self.keyring is not None:
            self.keyring.clear(self.FRN_KEYRING, st.frn_email)
        st.frn_email, st.frn_callsign, st.frn_name = account.email, account.callsign, account.name
        st.frn_country, st.frn_city = account.country, account.city
        self.save_settings()
        if self.keyring is None:
            return False
        if remember_password and account.password:
            return self.keyring.store(self.FRN_KEYRING, account.email, account.password)
        self.keyring.clear(self.FRN_KEYRING, account.email)
        return False

    def frn_connect(self, server: VoiceServer, account, *, remember_password: bool = False, on_error=None) -> bool:
        """Log in to an FRN server and net with the user's own account. Never retried automatically."""
        if (self.live_frn is None or self.runner is None or not server.needs_account or not server.connectable
                or account.problems()):
            return False
        self.save_frn_account(account, remember_password=remember_password)
        self._stop_receiver()
        self._use_session(self.live_frn)
        self.live_frn.set_audio(noise_suppression=self.audio.noise_gate, echo_cancel=self.audio.echo_cancel,
                                mic_level=self.audio.mic_level)
        self._ptt_connecting = self.runner.submit(self.live_frn.connect(server, account),
                                                  on_error=on_error or (lambda e: log.info("FRN: %s", e)))
        return True

    def frn_register(self, account, on_done, on_error, sysman=None) -> bool:
        """Send the registration the user saw and confirmed. on_done('ok'|'name_taken'|'rejected'), main thread."""
        if self.runner is None:
            return False
        from modules.world_ptt import frn
        coro = frn.register(account, sysman or frn.DEFAULT_SYSMAN)
        self.runner.submit(coro, on_done=on_done, on_error=on_error)
        return True

    def ptt_disconnect(self) -> None:
        self.radio.force_release()
        pending, self._ptt_connecting = self._ptt_connecting, None
        if pending is not None and not pending.done():
            pending.cancel()                 # Cancel while connecting
        if self.live_ptt is not None and self.runner is not None:
            self.runner.submit(self.live_ptt.disconnect(), on_error=lambda e: log.warning("disconnect: %s", e))

    def pin_certificate(self, key: str, fingerprint: str) -> None:
        """Main thread: remember a self-signed server certificate after the first successful login."""
        if self.userdata.known_certs.get(key) != fingerprint:
            self.userdata.known_certs[key] = fingerprint
            self.save_userdata()

    def toggle_favorite_server(self, server: VoiceServer) -> bool:
        on = self.userdata.toggle_favorite_server(server.address)
        self.save_userdata()
        return on

    def polish_servers(self) -> list[VoiceServer]:
        """POLISH RADIO COMMUNITY: Polish servers of the catalogue and the user's own in Polish categories."""
        return [s for s in self.voice_servers() if s.country == "PL" or s.category.startswith("pl-")]

    def forget_server(self, server: VoiceServer) -> None:
        if self.userdata.remove_server(server.host, server.port):
            self.save_userdata()

    def ptt_live_roster(self, channels, users, current: str | None) -> None:
        """Main thread: the server's channel tree and the users of our channel."""
        if self.live_ptt is None or not self.live_ptt.connected:
            return
        self.channels.set_channels(channels)
        self.channels.set_users(users)
        if current:
            self._select_live(current)
        self.bus.publish(Topic.CHANNELS_CHANGED, None)

    def _select_live(self, key: str) -> None:
        self.channels.select(key)

    def connected_server(self) -> VoiceServer | None:
        live = self.live_ptt
        return live.server if live is not None and live.connected else None

    def is_rf_linked(self, server: VoiceServer | None) -> bool:
        """True if what is said on this server can go out over radio gateways (catalogue entry or flag)."""
        if server is None:
            return False
        return server.rf_linked or any(s.rf_linked and s.address == server.address for s in self.voice_servers())

    def rf_bridge_pending(self) -> VoiceServer | None:
        """The connected radio-linked server whose warning the user has not accepted yet, else None."""
        srv = self.connected_server()
        if self.is_rf_linked(srv) and srv.address not in self.settings.rf_bridge_ack:
            return srv
        return None

    def ptt_press(self) -> bool:
        """TALK pressed (mouse or Space). On a radio-linked server the first press only asks: never TX
        before the user accepted that the voice may be retransmitted over radio."""
        srv = self.rf_bridge_pending()
        if srv is not None:
            self.bus.publish(Topic.RF_BRIDGE_WARNING, srv)
            return False
        return self.radio.press()

    def accept_rf_bridge(self, server: VoiceServer) -> None:
        if server.address not in self.settings.rf_bridge_ack:
            self.settings.rf_bridge_ack.append(server.address)
            self.save_settings()

    def ptt_tx_start(self) -> None:
        live = self.live_ptt
        if live is not None and live.connected:
            if not live.start_transmit():
                log.warning("PTT: transmit not possible (%s)", live.tx_error)
                self.bus.publish(Topic.PTT_NOTICE, live.tx_error)
                self.radio.force_release()
            return
        if self.runner is not None:
            self.runner.submit(self.ptt_backend.start_transmit())

    def ptt_tx_stop(self) -> None:
        live = self.live_ptt
        if live is not None and (live.connected or live.client.transmitting):
            live.stop_transmit()
            return
        if self.runner is not None:
            self.runner.submit(self.ptt_backend.stop_transmit())

    def _on_ptt_state(self, state: PttState) -> None:
        previous, self.ptt_state = self.ptt_state, state
        live = state.link in (PttLink.CONNECTING, PttLink.CONNECTED)
        self.radio.set_demo(not live)
        if state.link is PttLink.CONNECTED and previous.link is not PttLink.CONNECTED and state.server:
            self.userdata.note_recent_server(state.server.address)
            self.save_userdata()
        if previous.link is PttLink.CONNECTED and state.link is not PttLink.CONNECTED:
            self._restore_demo_channels()

    def _restore_demo_channels(self) -> None:
        self.radio.force_release()
        self.channels.set_channels(demo_data.CHANNELS)
        self.channels.set_users(demo_data.USERS)
        self._channel_id = None
        self.channels.select(self.settings.last_channel) or self.channels.select("world-01")
        self.bus.publish(Topic.CHANNELS_CHANGED, None)

    # ---------------------------------------------------------------- audio meters
    def audio_level(self, source: str, level: float) -> None:
        self.bus.publish(Topic.AUDIO_LEVEL, AudioLevel(source, level))

    def set_mic_monitor(self, on: bool) -> bool:
        """Start/stop the read-only microphone meter. Returns whether it is running."""
        self.settings.mic_monitor = on
        if self.mic is None:
            return False
        if on:
            ok = self.mic.start_sync()
            if not ok:
                log.warning("microphone monitor unavailable: %s", self.mic.error)
            return ok
        self.mic.stop_sync()
        return False
