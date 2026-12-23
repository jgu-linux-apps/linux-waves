"""Linux Waves entry point."""
from __future__ import annotations

import logging
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from core.asyncrunner import AsyncRunner  # noqa: E402
from core.config import SettingsStore  # noqa: E402
from core.i18n import set_language  # noqa: E402
from core.userdata import UserDataStore  # noqa: E402
from core.events import EventBus  # noqa: E402
from core.logsetup import setup_logging  # noqa: E402
from core.paths import AppPaths  # noqa: E402
from core.radio import RadioController  # noqa: E402
from core.version import APP_ID, APP_NAME, VERSION  # noqa: E402
from modules.world_ptt.channels import ChannelService  # noqa: E402
from modules.world_ptt.demo_backend import DemoPTTBackend  # noqa: E402
from modules.world_sdr.directory import DirectoryCache, DirectoryService  # noqa: E402
from modules.world_sdr.kiwisdr import KiwiSDRReceiver  # noqa: E402
from modules.world_sdr.openwebrx import OpenWebRXReceiver  # noqa: E402
from modules.world_sdr.checked import EXTRA, EXTRA_SOURCE  # noqa: E402
from modules.world_sdr.receiverbook import (CombinedDirectoryService, ReceiverbookCache,  # noqa: E402
                                            ReceiverbookService)
from modules.world_sdr.router import ReceiverRouter  # noqa: E402
from modules.world_sdr.rtlsdr import plugged  # noqa: E402
from modules.world_sdr.synthetic import SyntheticSDRBackend  # noqa: E402
from modules.world_sdr.usb import UsbReceiver  # noqa: E402

from .context import AppContext  # noqa: E402
from .ptt_live import ECHO_PROBE, LivePTT  # noqa: E402

log = logging.getLogger("linux-waves")


class GLibScheduler:
    """core.scheduler.Scheduler on top of the GLib main loop."""

    def call_later(self, seconds: float, callback):
        def fire() -> bool:
            callback()
            return GLib.SOURCE_REMOVE
        return GLib.timeout_add(max(1, int(seconds * 1000)), fire)

    def cancel(self, handle) -> None:
        if handle and GLib.MainContext.default().find_source_by_id(handle) is not None:
            GLib.source_remove(handle)


def idle_dispatch(fn) -> None:
    def run() -> bool:
        fn()
        return GLib.SOURCE_REMOVE
    GLib.idle_add(run)


def build_context(paths: AppPaths) -> AppContext:
    bus = EventBus(dispatcher=idle_dispatch)
    store = SettingsStore(paths.settings_file)
    settings = store.load()
    runner = AsyncRunner(dispatcher=idle_dispatch)
    ptt = DemoPTTBackend()
    sdr = SyntheticSDRBackend(prefill=220)
    ctx: AppContext | None = None
    radio = RadioController(bus, GLibScheduler(),     # TX goes to the real voice server when connected
                            on_tx_start=lambda: ctx.ptt_tx_start(),
                            on_tx_stop=lambda: ctx.ptt_tx_stop())
    udstore = UserDataStore(paths.userdata_file)
    userdata = udstore.load()
    ctx = AppContext(bus=bus, settings=settings, store=store, radio=radio,
                     channels=ChannelService(bus, userdata.favorites), ptt_backend=ptt, sdr_backend=sdr,
                     runner=runner, userdata=userdata, userdata_store=udstore)
    mic_factory = None
    try:
        from modules.audio.gst import GstMicCapture, GstMicMonitor, GstPlayback
        from modules.audio.hush import HushSink
        def hush_applies() -> bool:            # FM channels and the AM airband: music elsewhere can sound as even as hiss
            st = ctx.receiver_state
            return st.mode == "FM" or (st.mode in ("AM", "AMN") and 108_000 <= st.frequency_khz <= 137_000)
        ctx.playback = HushSink(GstPlayback(on_level=lambda v: ctx.audio_level("playback", v)),
                                enabled=ctx.settings.receiver_hush, applies=hush_applies)
        ctx.mic = GstMicMonitor(on_level=lambda v: ctx.audio_level("mic", v))
        ctx.voice_playback = GstPlayback(on_level=lambda v: ctx.audio_level("playback", v), echo_probe=ECHO_PROBE)

        def mic_factory(on_frame, frame_bytes):
            return GstMicCapture(on_frame, frame_bytes, on_level=lambda v: ctx.audio_level("mic", v))
    except (ImportError, ValueError) as exc:          # GStreamer missing: the app still runs, without audio
        log.warning("GStreamer not available, audio disabled: %s", exc)
    ctx.live_ptt = LivePTT(bus, idle_dispatch, on_roster=ctx.ptt_live_roster, on_remote_talk=ctx.radio.remote_rx,
                           cert_lookup=lambda key: ctx.userdata.known_certs.get(key),
                           cert_save=lambda key, fp: idle_dispatch(lambda: ctx.pin_certificate(key, fp)),
                           mic_factory=mic_factory, playback=ctx.voice_playback)
    ctx.live_mumble = ctx.live_ptt
    from app.credentials import KeyringStore
    from app.frn_live import LiveFRN
    ctx.keyring = KeyringStore()
    ctx.live_frn = LiveFRN(bus, idle_dispatch, on_roster=ctx.ptt_live_roster, on_remote_talk=ctx.radio.remote_rx,
                           mic_factory=mic_factory, playback=ctx.voice_playback)
    if ctx.playback is not None:
        # one backend for the WORLD SDR tab: KiwiSDR (0-30 MHz) or OpenWebRX (VHF/UHF), chosen per address
        kiwi = KiwiSDRReceiver(ctx.receiver_state_changed, ctx.playback, on_spectrum=ctx.receiver_spectrum)
        owrx = OpenWebRXReceiver(ctx.receiver_state_changed, ctx.playback, on_spectrum=ctx.receiver_spectrum)
        own = UsbReceiver(ctx.receiver_state_changed, ctx.playback, ctx.usb_options, on_spectrum=ctx.receiver_spectrum)
        ctx.receiver = ReceiverRouter(kiwi, owrx, directory=lambda: ctx.directory, own=own)
        ctx.usb_scan = plugged
        ctx.receiver.spectrum_enabled = ctx.settings.analyzer_enabled
    ctx.directory_service = CombinedDirectoryService(
        DirectoryService(DirectoryCache(paths.directory_cache)),
        ReceiverbookService(ReceiverbookCache(paths.directory_cache.with_name("receiverbook.json"))),
        EXTRA, EXTRA_SOURCE)
    return ctx


class LinuxWavesApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        GLib.set_application_name(APP_NAME)
        self.paths = AppPaths.default()
        self.ctx: AppContext | None = None
        self.window = None
        self.icons = None

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        self.paths.ensure()
        setup_logging(self.paths.log_file)
        from ui.resources import ICONS
        from ui.theme import ThemeManager
        display = Gdk.Display.get_default()
        if display is None:
            raise SystemExit("Linux Waves needs a graphical session (no display found).")
        Gtk.IconTheme.get_for_display(display).add_search_path(str(ICONS))
        set_language(store_language(self.paths))
        self.ctx = build_context(self.paths)
        from ui.app_icon import IconSwitcher
        self.icons = IconSwitcher(write_dock_icon=self.ctx.settings.dock_icon_follows_theme)
        self.ctx.theme = ThemeManager(self.ctx.bus)
        self.ctx.theme.apply(self.ctx.settings.theme)
        for name, cb, accels in (("preferences", self._preferences, ["<Control>comma"]),
                                 ("about", self._about, ["F1"]),
                                 ("quit", lambda *_: self._quit(), ["<Control>q"])):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", cb)
            self.add_action(act)
            self.set_accels_for_action(f"app.{name}", accels)
        log.info("%s %s starting", APP_NAME, VERSION)

    def do_activate(self) -> None:
        if self.window is None:
            from ui.window import MainWindow
            assert self.ctx is not None
            self.ctx.start()
            self.window = MainWindow(self, self.ctx)
            smoke = os.environ.get("LINUX_WAVES_SMOKE_SECONDS")
            if smoke:            # used by tests/test_launch.py: start, run briefly, quit cleanly
                GLib.timeout_add(int(float(smoke) * 1000), self._smoke_quit)
            else:
                GLib.timeout_add_seconds(5, lambda: self.ctx.check_update_daily() and False)
        self.window.present()

    def _smoke_quit(self) -> bool:
        assert self.ctx is not None and self.window is not None
        frames = self.window.spectrum.canvas.frames_received
        print(f"smoke: frames={frames} state={self.ctx.radio.state.value} theme={self.ctx.theme.palette.name}",
              flush=True)
        self._quit()
        return GLib.SOURCE_REMOVE

    def do_shutdown(self) -> None:
        if self.ctx is not None:
            self.ctx.shutdown()
        Adw.Application.do_shutdown(self)

    def _quit(self) -> None:
        if self.window is not None:
            self.window.close()
        self.quit()

    def _preferences(self, *_a: object) -> None:
        from ui.dialogs import PreferencesDialog
        assert self.ctx is not None
        PreferencesDialog(self.ctx).present(self.window)

    def _about(self, *_a: object) -> None:
        from ui.dialogs import show_about
        show_about(self.window)


def store_language(paths: AppPaths) -> str:
    return SettingsStore(paths.settings_file).load().language


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv
    if "--usb-check" in args:                # in a terminal, without a window
        from .usb_check import main as usb_check
        set_language(store_language(AppPaths.default()))
        return usb_check()
    return LinuxWavesApp().run(args)
