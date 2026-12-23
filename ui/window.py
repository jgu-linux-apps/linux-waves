"""Main window: Listen, Talk and Map, the now-playing bar and a status line.

v0.0.12: the app opens on Listen (home_view.py). Its second page ("details") holds the receiver panel, spectrum and
dial. The channel column and the TALK key belong to Talk. The made-up panel of the first versions is shown only in
demo mode (Settings, or no network): there Talk is the old dashboard and the app opens on it."""
from __future__ import annotations

import logging
import math
import random
import time
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.events import Topic  # noqa: E402
from core.models import (LIVE_STATION_ID, AudioLevel, AudioSettings, Channel, RadioState, ReceiverState,  # noqa: E402
                         Protocol, PttLink, PttState, ReceiverStatus, SpectrumFrame, Station, StationKind)
from modules import updates  # noqa: E402
from core.version import APP_NAME, VERSION  # noqa: E402
from modules import NAVIGATION  # noqa: E402
from modules.world_sdr.smeter import s_meter, s_meter_dbm  # noqa: E402

from .channel_header import ChannelHeader  # noqa: E402
from .channels_panel import ChannelsPanel  # noqa: E402
from .home_view import HomeView  # noqa: E402
from .map_view import MapPanel  # noqa: E402
from .people import PeopleList  # noqa: E402
from .radio_panel import RadioPanel  # noqa: E402
from .receiver_finder import ReceiverFinder  # noqa: E402
from .receiver_panel import ReceiverPanel  # noqa: E402
from .spectrum_view import SpectrumPanel  # noqa: E402
from .talk_view import TalkView  # noqa: E402
from .theme import THEME_LABELS  # noqa: E402
from .widgets import LevelMeter, LogoMark  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

log = logging.getLogger(__name__)

STATUS_TEXT = {RadioState.IDLE: N_("RX • DEMO"), RadioState.RX: N_("RX • DEMO"), RadioState.TX: N_("TX • DEMO"),
               RadioState.OFFLINE: N_("OFFLINE")}
LIVE_STATUS_TEXT = {RadioState.IDLE: N_("READY • MUMBLE"), RadioState.RX: N_("RX • MUMBLE"),
                    RadioState.TX: N_("TX • MUMBLE"), RadioState.OFFLINE: N_("OFFLINE")}
NOTICES = {"no_microphone": N_("No microphone available – check the sound settings."),
           "no_gsm": N_("The GSM voice codec (libgsm1) is missing."),
           "frn_no_floor": N_("The FRN server did not give you the floor (someone may be talking, or this net "
                              "allows only approved users to talk)."),
           "frn_dropped": N_("The FRN server ended the connection."),
           "no_codec": N_("The Opus voice codec (libopus0) is missing."),
           "not_connected": N_("Not connected to a voice server.")}

USB_LOOK_S = 3               # how often the app looks whether a USB receiver was plugged in
RIGHT_COLUMN_WIDTH = 340     # TALK key (236 px) + margins
LEFT_COLUMN_WIDTH = RIGHT_COLUMN_WIDTH   # channels: same as the right column; the centre takes the rest
MEDIUM_COLUMNS = (290, 290)  # (left, right) at most 1520sp wide
NARROW_COLUMNS = (260, 270)  # at most 1260sp, down to the 1100 px minimum: the TALK key still fits


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application, ctx: "AppContext") -> None:
        super().__init__(application=app, title=APP_NAME)
        self.ctx = ctx
        s = ctx.settings
        self.add_css_class("lw-window")
        self.set_default_size(s.window_width, s.window_height)
        self.set_size_request(1100, 680)
        if s.window_maximized:
            self.maximize()
        pal = ctx.theme.palette
        self._started = time.monotonic()
        self._frame_count = 0
        self._space_down = False
        self._subs = []
        self._playback_level = 0.0
        self._live_key: tuple = ()
        self._home_key: tuple = ()
        self.demo = ctx.demo()
        self._tab = "world_ptt" if self.demo else "world_sdr"
        self._listen_page = "home"                   # or "details": receiver panel, spectrum, dial
        self._dir_cache: tuple = (None, [])
        self._mic_level = 0.0
        self._ptt_shown: tuple = ()

        view = Adw.ToolbarView(top_bar_style=Adw.ToolbarStyle.FLAT, bottom_bar_style=Adw.ToolbarStyle.FLAT)
        view.add_css_class("lw-root")
        view.add_top_bar(self._build_topbar(pal))
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.append(self._build_body(pal))
        body.append(self.now)
        view.set_content(body)
        view.add_bottom_bar(self._build_statusbar())
        self.set_content(view)
        self._build_breakpoints()

        bus = ctx.bus
        self._subs += [bus.subscribe(Topic.THEME_CHANGED, self._on_theme),
                       bus.subscribe(Topic.RADIO_STATE, self._on_radio_state),
                       bus.subscribe(Topic.CHANNEL_SELECTED, self._on_channel),
                       bus.subscribe(Topic.SPECTRUM_FRAME, self._on_frame),
                       bus.subscribe(Topic.SPECTRUM_SOURCE, self._on_spectrum_source),
                       bus.subscribe(Topic.UPDATE, self.show_update),
                       bus.subscribe(Topic.USB_DEVICES, lambda _d: self.home.usb_changed()),
                       bus.subscribe(Topic.RECEIVER_STATE, self._on_receiver),
                       bus.subscribe(Topic.DIRECTORY_LOADED, self._on_directory),
                       bus.subscribe(Topic.AUDIO_LEVEL, self._on_audio_level),
                       bus.subscribe(Topic.FAVORITES_CHANGED, lambda _f: self._refresh_favorites()),
                       bus.subscribe(Topic.PTT_STATE, self._on_ptt_state),
                       bus.subscribe(Topic.CHANNELS_CHANGED, lambda _n: self._refresh_channels()),
                       bus.subscribe(Topic.PTT_NOTICE, self._on_ptt_notice),
                       bus.subscribe(Topic.RF_BRIDGE_WARNING, self._on_rf_bridge_warning),
                       bus.subscribe(Topic.SERVERS_STATUS, self._on_servers_status)]

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key_pressed)
        keys.connect("key-released", self._on_key_released)
        self.add_controller(keys)
        self.connect("notify::is-active", self._on_active_changed)
        self.connect("close-request", self._on_close)
        self._meter_timer = GLib.timeout_add(33, self._animate_meters)
        self._uptime_timer = GLib.timeout_add_seconds(20, self._update_uptime)
        self._usb_timer = GLib.timeout_add_seconds(USB_LOOK_S, self._look_for_usb) if ctx.usb_scan is not None else 0
        self._update_uptime()

        self.channels.set_channels(ctx.channels.all(), ctx.channels.favorites())
        self._set_users()
        self.map.canvas.set_data(ctx.stations, ctx.links)
        self._refresh_community()
        if ctx.map_live():               # real voice servers at once (positions are built in), counts follow
            self._update_live_marker(None)
            self.map.show_home()
            GLib.timeout_add(400, lambda: ctx.refresh_map_data() and False)
        if ctx.channels.current:
            self._on_channel(ctx.channels.current)
        self._on_radio_state(ctx.radio.state)
        self.radio.set_gated(not self.demo)
        if not self.demo:
            self.channels.set_beside_servers()
        self._refresh_conn_label()
        self.tab_buttons[self._tab].set_active(True)
        self._show_tab()
        ctx.look_for_usb()

    def _look_for_usb(self) -> bool:
        self.ctx.look_for_usb()
        return GLib.SOURCE_CONTINUE

    # ------------------------------------------------------------------ build
    def _build_topbar(self, pal) -> Gtk.Widget:
        bar = Adw.HeaderBar(css_classes=["lw-topbar"])
        brand = Gtk.Box(spacing=12, margin_start=8)
        self.logo = LogoMark(pal)
        brand.append(self.logo)
        names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        names.append(Gtk.Label(label=_("LINUX WAVES"), xalign=0, css_classes=["lw-brand-title"]))
        self.brand_sub = Gtk.Label(label=_("Global Radio Communication"), xalign=0, css_classes=["lw-brand-sub"])
        names.append(self.brand_sub)
        brand.append(names)
        bar.pack_start(brand)

        tabs = Gtk.Box(spacing=2, css_classes=["lw-tabs"], valign=Gtk.Align.CENTER)
        self.tab_buttons: dict[str, Gtk.ToggleButton] = {}
        self.tab_labels: list[Gtk.Label] = []
        first = None
        for m in NAVIGATION:
            b = Gtk.ToggleButton(css_classes=["lw-tab"], visible=m.id != "find")     # the finder opens from Listen
            box = Gtk.Box(spacing=9)
            box.append(Gtk.Image(icon_name=m.icon))
            lbl = Gtk.Label(label=_(m.title))
            self.tab_labels.append(lbl)
            box.append(lbl)
            b.set_child(box)
            b.set_tooltip_text(f"{_(m.title)}\n{_(m.hint)}" if m.hint else _(m.title))
            if first is None:
                first = b
            else:
                b.set_group(first)
            b.connect("toggled", self._on_tab, m.id)
            self.tab_buttons[m.id] = b
            tabs.append(b)
        bar.set_title_widget(tabs)

        self.status_pill = Gtk.Box(spacing=8, css_classes=["lw-status-pill", "idle"], valign=Gtk.Align.CENTER,
                                   margin_end=10)
        self.status_pill.append(Gtk.Box(css_classes=["lw-dot"], valign=Gtk.Align.CENTER))
        self.status_label = Gtk.Label(label=_(STATUS_TEXT[RadioState.IDLE]))
        self.status_pill.append(self.status_label)
        for button in self._settings_buttons():
            bar.pack_end(button)
        bar.pack_end(self.status_pill)
        return bar

    def _settings_buttons(self) -> list[Gtk.Widget]:
        """Right to left, as Gtk packs them: help, settings."""
        helpb = Gtk.Button(css_classes=["lw-bar-btn"], tooltip_text=_("Help and about (F1)"), valign=Gtk.Align.CENTER)
        hb = Gtk.Box(spacing=8)
        hb.append(Gtk.Image(icon_name="help-about-symbolic"))
        self.help_label = Gtk.Label(label=_("Help"))
        hb.append(self.help_label)
        helpb.set_child(hb)
        helpb.set_action_name("app.about")
        settings = Gtk.Button(css_classes=["lw-bar-btn"], tooltip_text=_("Settings (Ctrl+,)"), valign=Gtk.Align.CENTER)
        sb = Gtk.Box(spacing=8)
        sb.append(Gtk.Image(icon_name="emblem-system-symbolic"))
        self.settings_label = Gtk.Label(label=_("Settings"))
        sb.append(self.settings_label)
        settings.set_child(sb)
        settings.set_action_name("app.preferences")
        return [helpb, settings]

    def _build_body(self, pal) -> Gtk.Widget:
        ctx = self.ctx
        body = Gtk.Box(spacing=10, margin_start=10, margin_end=10, margin_top=10, margin_bottom=10, vexpand=True)
        self.channels = ChannelsPanel(on_select=lambda cid: ctx.channels.select(cid),
                                      on_favorite=ctx.toggle_favorite, on_find_server=self.open_server_finder,
                                      on_disconnect=ctx.ptt_disconnect,
                                      on_community_server=self._community_server,
                                      on_polish_servers=lambda: self.open_server_finder("PL"))
        self.channels.set_hexpand(False)          # inner hexpand must not steal width from the map
        # exactly LEFT_COLUMN_WIDTH: the frame ignores the panel's natural width (long names ellipsize)
        left = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.NEVER,
                                  propagate_natural_width=False, child=self.channels, hexpand=False)
        left.set_size_request(LEFT_COLUMN_WIDTH, -1)
        self.left_col = left
        body.append(left)

        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True)
        self.header = ChannelHeader(pal)
        center.append(self.header)
        self.receiver = ReceiverPanel(ctx)
        self.receiver.set_visible(False)            # shown in the WORLD SDR tab
        self.now = self.receiver.listen.now         # what plays, Stop, volume: the bar along the bottom
        for side in ("start", "end", "bottom"):
            getattr(self.now, f"set_margin_{side}")(10)
        self.receiver.listen.on_voice_connect = lambda srv: self._connect_server(srv, ctx.ensure_username(), "", False)
        self.now.set_visible(False)
        self.spec_btn = Gtk.Button(css_classes=["lw-chip", "lw-home-chip"], valign=Gtk.Align.CENTER, visible=False,
                                   tooltip_text=_("Spectrum, tuning, frequency, mode and band of the receiver"))
        self.spec_btn.connect("clicked", self._toggle_details)
        self.now.actions.append(self.spec_btn)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True,
                               hhomogeneous=False, vhomogeneous=False)      # hidden pages must not widen the window
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL, wide_handle=False, vexpand=True,
                               shrink_start_child=False, shrink_end_child=False)
        self.map = MapPanel(pal, on_select=self._on_station, on_connect=self._connect_station,
                            on_show_receivers=self._show_public_receivers,
                            on_disconnect=self.receiver.listen.disconnect_all,
                            home=lambda: self.receiver.listen.home()[0], now_playing=self._playing_name)

        def place_changed() -> None:
            self.map.show_home()
            self.finder.refresh_place()
            self.home.looked_up()
        self.receiver.listen.on_place = place_changed
        self.map.add_css_class("lw-panel")
        self.map.set_size_request(-1, 220)
        self.spectrum = SpectrumPanel(pal, on_tune=ctx.spectrum_tune, on_mode=ctx.set_mode,
                                      on_analyzer=ctx.set_analyzer, on_range=ctx.set_spectrum_range)
        self.spectrum.set_range(ctx.settings.spec_db_top, ctx.settings.spec_db_bottom, ctx.settings.spec_contrast)
        self.spectrum.set_source(ctx.spectrum_source)
        self.spectrum.set_size_request(-1, 170)      # v0.0.6: room for the receiver panel and the tuning dial
        self.paned.set_start_child(self.map)
        # analyser + tuning dial (knob, dial scale with the needle); the wheel over the spectrum tunes too
        from .tuning_dial import TuningDial
        self.dial = TuningDial(pal, on_tune=ctx.spectrum_tune, limits=self._tune_limits,
                               step_hz=ctx.settings.tune_step_hz, on_step=self._step_changed,
                               on_scan_stop=self._scan_stopped, sensitivity=ctx.settings.scan_sensitivity)
        self.dial.attach_wheel(self.spectrum.canvas)
        self.dial.set_visible(False)                # shown in the WORLD SDR tab
        self.analyser = analyser = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.spectrum.set_vexpand(True)
        analyser.append(self.spectrum)
        analyser.append(self.dial)
        self.paned.set_end_child(analyser)
        # the line between the receiver panel and the map/analyser can be dragged: a taller panel shows more
        # receivers in its list (v0.0.6)
        dash = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL, wide_handle=True, vexpand=True,
                         start_child=self.receiver, end_child=self.paned, resize_end_child=False,
                         shrink_start_child=False, shrink_end_child=False, css_classes=["lw-rx-split"])
        self.rx_split = dash
        self._split_save = 0
        self.spectrum.size_btn.connect("clicked", self._toggle_spectrum_size)
        dash.connect("notify::position", self._split_moved)
        self.stack.add_named(dash, "dashboard")
        self.finder = ReceiverFinder(ctx, self.receiver.connect_to, self.receiver.listen,
                                     on_voice_servers=self.open_server_finder, on_back=self.show_home)
        self.receiver.on_find = lambda: self.select_tab("find")
        self.stack.add_named(self.finder, "find")
        self.home = HomeView(ctx, self.receiver.listen, self.open_details, self.open_finder)
        self.stack.add_named(self.home, "home")
        self.receiver.listen.on_back = self.show_home
        self.receiver.listen.on_marks = self.home.mark
        self.receiver.listen.on_cancel = self.home.cancel
        self.receiver.listen.on_searched = self.home.refresh
        self.talk = TalkView(pal, on_join=self._community_server, on_all=self.open_server_finder,
                             on_address=lambda: self.open_server_finder(own_address=True), on_sound=self.open_sound)
        self.stack.add_named(self.talk, "talk")
        center.append(self.stack)
        body.append(center)

        self.radio = RadioPanel(pal, AudioSettings(ctx.settings.mic_level, ctx.settings.speaker_level,
                                                   ctx.settings.noise_gate, ctx.settings.echo_cancel,
                                                   ctx.settings.receiver_hush),
                                on_press=self._ptt_press, on_release=ctx.radio.release, on_audio=ctx.set_audio,
                                on_mic_monitor=ctx.set_mic_monitor, mic_monitor=ctx.settings.mic_monitor,
                                live_audio=ctx.playback is not None, simple=not self.demo)
        self.people = PeopleList(pal)
        self._key_shown = self.demo
        # fixed, narrow column (v0.0.5: about half of before); the map and the analyser take the rest
        right = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_width=False,
                                   child=self.radio, hexpand=False)
        right.set_size_request(RIGHT_COLUMN_WIDTH, -1)
        self.right_col = right
        if not self.demo:                           # people above the sound; the TALK key moves (_place_key)
            self.radio.insert_child_after(self.people, self.radio.key_card)
            self.radio.set_vexpand(True)
        self.now_meter = LevelMeter(pal, "green")
        self.now.add_sound(self.now_meter, self.radio.spk_scale.get_adjustment(), self.radio.hush,
                           self.receiver.listen.follow)
        body.append(right)
        self._paned_init = False
        self.paned.connect("notify::max-position", self._init_paned)
        return body

    def _tune_limits(self) -> tuple[float, float] | None:
        """Where the dial may go: the band the OpenWebRX tuner is on, the KiwiSDR range, else the demo span."""
        st = self.ctx.receiver_state
        if self.ctx.spectrum_source.kind == "real" and st.status is ReceiverStatus.CONNECTED:
            if st.band_hi_hz > st.band_lo_hz and (st.info is None or st.info.kind != "usb"):
                return st.band_lo_hz, st.band_hi_hz
            if st.info is not None and st.info.max_hz > st.info.min_hz:
                return st.info.min_hz, st.info.max_hz
        return None

    def _scan_stopped(self, hz: float, sensitivity: str) -> None:
        if self.ctx.settings.scan_sensitivity != sensitivity:
            self.ctx.settings.scan_sensitivity = sensitivity
            self.ctx.save_settings()
        if hz:
            self.toast(_("Scan stopped: signal at {mhz} MHz").format(mhz=f"{hz / 1e6:.4f}".replace(".", ",")))

    def _step_changed(self, step: int) -> None:
        self.ctx.settings.tune_step_hz = step
        self.ctx.save_settings()

    def _split_moved(self, paned: Gtk.Paned, _p: object) -> None:
        if not paned.props.position_set or not self.receiver.get_visible() or not self.paned.get_visible():
            return
        pos = paned.get_position()                  # at the very bottom: "as tall as fits", also in a larger window
        self.ctx.settings.sdr_list_height = 0 if pos >= paned.props.max_position - 2 else pos
        if self._split_save:
            GLib.source_remove(self._split_save)

        def save() -> bool:
            self._split_save = 0
            self.ctx.save_settings()
            return GLib.SOURCE_REMOVE
        self._split_save = GLib.timeout_add(800, save)

    def _toggle_spectrum_size(self, *_a: object) -> None:
        self.ctx.settings.sdr_spectrum_big = not self.ctx.settings.sdr_spectrum_big
        self.ctx.settings.sdr_list_height = 0
        self.ctx.save_settings()
        self._size_spectrum(True)

    def _size_spectrum(self, sdr: bool) -> None:
        """Listen: a low strip, so that the station list gets the room; one click makes it tall."""
        big = self.ctx.settings.sdr_spectrum_big
        self.spectrum.size_btn.set_visible(sdr)
        self.spectrum.size_btn.set_label(_("Make smaller") if big else _("Enlarge"))
        self.spectrum.set_size_request(-1, (330 if big else 150 if self.get_height() < 850 else 210) if sdr else 170)
        if sdr:
            self._split_list()

    def _split_list(self) -> None:
        self.rx_split.set_position(self.ctx.settings.sdr_list_height or 10000)         # clamped to what fits

    def _playing_name(self) -> str:
        return self.now.title.get_label() if self.now.has_css_class("on") else ""

    def _refresh_top(self) -> None:
        """What belongs to this tab and to what is connected: side columns, now-playing bar, analyser."""
        ptt, rx = self.ctx.ptt_state.link, self.ctx.receiver_state.status
        joined = ptt is PttLink.CONNECTED
        playing = ptt in (PttLink.CONNECTED, PttLink.CONNECTING) or \
            rx in (ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING, ReceiverStatus.CONNECTED)
        talk = self._tab == "world_ptt"
        self.left_col.set_visible(talk and (self.demo or joined))
        key = (talk and (self.demo or joined)) or (joined and self._tab == "world_map")
        if not self.demo:
            self._place_key(talk)
        if not key and self._key_shown:
            self._release_talk()                     # the TALK key leaves the screen: nobody may stay on air
        self._key_shown = key
        self.right_col.set_visible(key)
        self.receiver.listen.set_talk_page(talk and not self.demo)
        self.now.set_visible(playing or not (talk and self.demo))
        self.header.set_visible(self.demo and talk and not playing)       # demo channel, demo signal
        live = rx is ReceiverStatus.CONNECTED
        details = self._tab == "world_sdr" and self._listen_page == "details"
        self.spec_btn.set_visible(live)
        self.spec_btn.set_label(_("Hide spectrum") if details else _("Show spectrum"))
        if self._tab == "world_sdr":                 # without a receiver there is nothing real to draw
            self.analyser.set_visible(self.demo or live)
            self.spectrum.set_visible(self.demo or self.ctx.spectrum_source.kind != "demo")      # the dial stays
        else:
            self.analyser.set_visible(self._tab != "world_map")
            self.spectrum.set_visible(self._tab != "world_map")
        # an empty lower half would still take its share of the height from the list above it
        lower = self._tab != "world_sdr" or self.analyser.get_visible()
        if lower != self.paned.get_visible():
            self.paned.set_visible(lower)
            if lower and self._tab == "world_sdr":
                self._split_list()

    def _place_key(self, talk: bool) -> None:
        """One TALK key: large in the middle of the Talk page, in the right column beside the map."""
        card, slot = self.radio.key_card, self.talk.key_slot
        self.people.set_visible(talk)
        if (card.get_parent() is slot) == talk:
            return
        self._release_talk()                         # it moves under the pointer: nobody may stay on air
        card.get_parent().remove(card)
        if talk:
            slot.append(card)
            card.set_css_classes([])
        else:
            self.radio.prepend(card)
            card.set_css_classes(["lw-panel"])

    def open_sound(self) -> None:
        """Microphone and sound settings before joining a server: the same controls as beside a conversation."""
        card = self.radio.audio_card
        if card.get_parent() is not self.radio:
            return
        self.radio.remove(card)
        self.radio.extras.set_expanded(True)
        view = Adw.ToolbarView(content=card)
        view.add_top_bar(Adw.HeaderBar())
        d = Adw.Dialog(title=_("Microphone and sound"), content_width=440, child=view)

        def closed(_d: Adw.Dialog) -> None:
            view.set_content(None)
            self.radio.append(card)
            self.radio.extras.set_expanded(False)
        d.connect("closed", closed)
        d.present(self)

    def _set_users(self) -> None:
        users = self.ctx.channels.users
        self.channels.set_users(users)
        self.people.set_users(users if self.ctx.ptt_state.link is PttLink.CONNECTED else [], self.ctx.ptt_state.username)

    def show_home(self) -> None:
        self._listen_page = "home"
        self.select_tab("world_sdr")
        self._show_tab()

    def open_finder(self, cat_id: str = "") -> None:
        """The receiver finder, looking for a service or (no id) at the whole list."""
        self.select_tab("find")
        if cat_id:
            self.finder.services[cat_id].set_active(True)

    def open_details(self, cat_id: str = "") -> None:
        """Second page of Listen: all channels and receivers of a service, frequency, spectrum, tuning."""
        listen = self.receiver.listen
        self._listen_page = "details"
        self.select_tab("world_sdr")
        self._show_tab()
        if cat_id or listen.cat is None:
            listen.select(cat_id or "rail")

    def _toggle_details(self, *_a: object) -> None:
        if self._tab == "world_sdr" and self._listen_page == "details":
            self.show_home()
        else:
            self.open_details()

    def _init_paned(self, paned: Gtk.Paned, _p: object) -> None:
        if not self._paned_init and paned.get_allocated_height() > 100:
            self._paned_init = True
            paned.set_position(int(paned.get_allocated_height() * 0.55))

    def _build_statusbar(self) -> Gtk.Widget:
        bar = Gtk.Box(spacing=12, css_classes=["lw-statusbar"])
        bar.append(Gtk.Image(icon_name="emblem-ok-symbolic", css_classes=["lw-conn-icon"]))
        self.conn_label = Gtk.Label(label=_("Demo mode: simulated server EU-AMS-01, no network connection"),
                                    ellipsize=3, xalign=0)    # narrow windows: shortened, full text in the tooltip
        bar.append(self.conn_label)
        bar.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL, css_classes=["lw-sep"]))
        self.uptime_label = Gtk.Label(label=_("Uptime: 0h 00m"), css_classes=["lw-label-dim"])
        bar.append(self.uptime_label)
        bar.append(Gtk.Box(hexpand=True))
        self.update_btn = Gtk.Button(css_classes=["lw-update"], visible=False,
                                     tooltip_text=_("Opens the download page in your browser"))
        self.update_btn.connect("clicked", lambda _b: Gtk.UriLauncher.new(updates.PAGE_URL).launch(self, None, None, None))
        bar.append(self.update_btn)
        bar.append(Gtk.Label(label=f"v{VERSION}", css_classes=["lw-label-faint"]))  # i18n: ignore
        self.show_update()
        return bar

    def show_update(self, _version: str = "") -> None:
        newer = self.ctx.newer_version()
        self.update_btn.set_label(_("New version {number}: download").format(number=newer) if newer else "")
        self.update_btn.set_visible(bool(newer))

    def _build_breakpoints(self) -> None:
        # Only the last matching breakpoint applies, so the narrow one repeats the wide one's setters.
        # The three tabs keep their names at every width (v0.0.12).
        # v0.0.7: the side columns get narrower too; with 340 px each the centre (about 600 px at least)
        # pushed the right column and the status bar out of windows below ~1320 px. Measured centre minimums
        # (Polish): header with stats ~760 px, spectrum toolbar with its source tag ~830 px (OpenWebRX).
        # The tag is not ellipsized: CSS letter-spacing makes GTK cut it even when there is room.
        for width, level in ((1600, "tag"), (1520, "medium"), (1260, "narrow")):
            bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(f"max-width: {width}sp"))
            bp.add_setter(self.spectrum.demo_tag, "visible", False)  # the plot keeps its own REAL/SYNTHETIC mark
            if level == "tag":
                self.add_breakpoint(bp)
                continue
            left, right = NARROW_COLUMNS if level == "narrow" else MEDIUM_COLUMNS
            bp.add_setter(self.left_col, "width-request", left)
            bp.add_setter(self.right_col, "width-request", right)
            if level == "narrow":
                bp.add_setter(self.now.volume, "visible", False)     # still in the sound menu next to it
                for lbl in self.spectrum.view_labels:                # icons with tooltips stay
                    bp.add_setter(lbl, "visible", False)
                bp.add_setter(self.receiver.live_tag, "visible", False)
                bp.add_setter(self.header.smeter, "content-width", 120)
                bp.add_setter(self.status_label, "visible", False)   # a coloured dot with a tooltip stays
            bp.add_setter(self.settings_label, "visible", False)     # the buttons keep icon and tooltip
            bp.add_setter(self.help_label, "visible", False)
            bp.add_setter(self.brand_sub, "visible", False)
            bp.add_setter(self.header.stats_box, "visible", False)   # values stay in the header tooltip
            bp.add_setter(self.header.stats_sep, "visible", False)
            self.add_breakpoint(bp)

    # ------------------------------------------------------------------ events
    def _on_theme(self, _name: str) -> None:
        pal = self.ctx.theme.palette
        self.logo.set_palette(pal)
        self.header.set_palette(pal)
        self.map.set_palette(pal)
        self.spectrum.canvas.set_palette(pal)
        self.dial.set_palette(pal)
        self.radio.set_palette(pal)
        self.now_meter.set_palette(pal)
        for view in (self.home, self.talk, self.people):
            view.set_palette(pal)
        self._set_users()

    def _on_radio_state(self, state: RadioState) -> None:
        self.radio.set_state(state)
        self._refresh_status_pill()
        if state is not RadioState.TX:
            self._space_down = False

    def _refresh_status_pill(self) -> None:
        state = self.ctx.radio.state
        live = self.ctx.receiver_state.status is ReceiverStatus.CONNECTED
        if self.ctx.ptt_state.link is PttLink.CONNECTED and (state is not RadioState.IDLE or not live):
            text, cls = _(LIVE_STATUS_TEXT[state]), state.value.lower()
        elif state is RadioState.TX or not live:
            text, cls = _(STATUS_TEXT[state]), state.value.lower()
        else:
            kind = self.ctx.receiver_state.info.kind if self.ctx.receiver_state.info else "kiwisdr"
            text, cls = (_("RX • OPENWEBRX") if kind == "openwebrx" else _("RX • MY ANTENNA") if kind == "usb" else
                         _("RX • KIWISDR")), "rx"
        self.status_label.set_label(text)
        self.status_pill.set_tooltip_text(text)
        self.status_pill.set_visible(self.demo or live or self.ctx.ptt_state.link is PttLink.CONNECTED)
        for c in ("idle", "rx", "tx", "offline"):
            self.status_pill.remove_css_class(c)
        self.status_pill.add_css_class(cls)

    def _on_channel(self, channel: Channel) -> None:
        self.header.set_channel(channel)
        self.channels.mark_current(channel.id)

    def _on_station(self, station: Station | None) -> None:
        self.ctx.bus.publish(Topic.STATION_SELECTED, station)

    def _on_spectrum_source(self, src) -> None:
        previous = self.spectrum.canvas.source
        self._refresh_top()
        self.spectrum.set_source(src)
        if src.kind != "real":
            for stations in self.receiver.listen.lists.values():
                stations.quiet()
        self.receiver.spectrum_note.set_label(
            _("Spectrum below: real, from this receiver") if src.kind == "real"
            else _("Analyser is off") if src.kind == "off"
            else _("Spectrum below: demo ({why})").format(why=src.message) if src.message and self.demo
            else _("No spectrum: {why}").format(why=src.message) if src.message
            else _("Real spectrum appears below once connected"))
        if src.kind == "demo" and src.message and src.message != previous.message:
            self.toast(src.message)               # why the analyser shows demo data again

    def _on_frame(self, frame: SpectrumFrame) -> None:
        if frame.synthetic and self.ctx.spectrum_source.kind == "real":
            return                                # a late demo frame while real data run
        if frame.synthetic and not self.demo:
            return                                # made-up data is for the demo panel only
        self.spectrum.canvas.push(frame)
        self.dial.set_frame(frame)
        self.receiver.listen.on_frame(frame)
        self._frame_count += 1
        if (frame.synthetic and self._frame_count % 6 == 0
                and self.ctx.receiver_state.status is not ReceiverStatus.CONNECTED):
            span = frame.stop_hz - frame.start_hz
            i = round((frame.marker_hz - frame.start_hz) / span * (len(frame.bins) - 1))
            lo, hi = max(0, i - 3), min(len(frame.bins), i + 4)
            db = max(frame.bins[lo:hi])
            level, label = s_meter(db)
            latency = 128 + int(6 * math.sin(time.monotonic() / 3))
            self.header.set_signal(level, label, latency)

    def _refresh_favorites(self) -> None:
        self.channels.set_channels(self.ctx.channels.all(), self.ctx.channels.favorites())

    def _refresh_channels(self) -> None:
        ctx = self.ctx
        self.channels.set_channels(ctx.channels.all(), ctx.channels.favorites())
        self._set_users()
        if ctx.channels.current:
            self.header.set_channel(ctx.channels.current)
            self.channels.mark_current(ctx.channels.current.id)

    # ------------------------------------------------------------------ WORLD PTT (Mumble)
    def open_server_finder(self, country: str = "", own_address: bool = False) -> None:
        from .server_finder import ServerFinder
        ServerFinder(self.ctx, self._connect_server, country=country, own_address=own_address).present(self)

    def _refresh_community(self) -> None:
        from .server_finder import COMMUNITY_SHORT, LANGUAGE_LABELS, category_title
        from modules.world_ptt import catalog

        def label(srv) -> str:
            return " • ".join((category_title(catalog.category_of(srv)), _(COMMUNITY_SHORT[srv.community])))
        if self.demo:                             # otherwise the Talk page itself is this list
            self.channels.community.set_servers(catalog.sort_servers(
                self.ctx.polish_servers() if self.talk.polish else [], self.ctx.server_status),
                                                self.ctx.server_status, label)
        self.talk.set_servers(self.ctx.voice_servers(), self.ctx.server_status, label, bool(self.ctx.settings.frn_email))

    def _community_server(self, server) -> None:
        if not server.connectable:          # unknown FRN net: show it in the catalogue with its explanation
            self.open_server_finder("PL")
            return
        self._connect_server(server, self.ctx.ensure_username(), "", False)

    def open_frn_login(self, server) -> None:
        from .frn_dialog import FrnDialog
        FrnDialog(self.ctx, server, self._frn_connect).present(self)

    def _frn_connect(self, server, account, remember_password: bool) -> None:
        self.select_tab("world_ptt")
        if not self.ctx.frn_connect(server, account, remember_password=remember_password):
            self.toast(_("FRN is not available in this build."))

    def _connect_server(self, server, username: str, password: str, remember: bool) -> None:
        if server.needs_account:            # FRN: account form first, nothing is sent before "Log in"
            self.open_frn_login(server)
            return
        if self._tab != "world_map":
            self.select_tab("world_ptt")
        if not self.ctx.ptt_connect(server, username, password, remember=remember):
            self.toast(_("Voice servers are not available in this build."))

    def _can_talk(self) -> bool:
        return self.demo or self.ctx.ptt_state.link is PttLink.CONNECTED

    def _ptt_press(self) -> None:
        if not self._can_talk() or not self.ctx.ptt_press():
            self.radio.ptt.held = False          # nothing started (warning shown or offline): draw it released
            self.radio.ptt.queue_draw()

    def _on_rf_bridge_warning(self, server) -> None:
        """First TALK on a radio-linked server: explain and ask. Accepting does not transmit; the user
        presses TALK again when ready."""
        if getattr(self, "_rf_dialog", None) is not None:
            return
        self.ctx.radio.force_release()
        d = Adw.AlertDialog(
            heading=_("This server is linked to radio"),
            body=_("{name} is connected to radio gateways. What you say while holding TALK can be "
                   "retransmitted on the air (CB / PMR / amateur radio) by stations in other places, and "
                   "heard by anyone listening there.\n\nRead the rules of this network on its website first. Usual "
                   "radio manners: speak politely, give your name or call sign, keep transmissions short, never interrupt an ongoing "
                   "conversation, and no music or advertising.\n\nLinux Waves never transmits on its own: "
                   "only while you hold TALK.").format(name=server.title))
        d.add_response("cancel", _("Do not talk"))
        if server.source:
            d.add_response("rules", _("Network website"))
        d.add_response("accept", _("I understand"))
        d.set_response_appearance("accept", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("cancel")
        d.set_close_response("cancel")
        self._rf_dialog = d

        def done(dialog, result) -> None:
            self._rf_dialog = None
            answer = dialog.choose_finish(result)
            if answer == "rules":
                Gtk.UriLauncher.new(server.source).launch(self, None, None, None)
            if answer == "accept":
                self.ctx.accept_rf_bridge(server)
                self.radio.set_rf_linked(True)
                self.toast(_("Hold TALK to speak. Your voice may go out over radio."))
        d.choose(self, None, done)

    def _on_ptt_state(self, state: PttState) -> None:
        if state.link is PttLink.CONNECTING:
            self.receiver.listen.cancel_search()      # a receiver found a moment later must not end this
        self.receiver.listen.update_voice(state)
        self.talk.set_state(state)
        self._set_users()
        self._refresh_top()
        self._mark_playing()
        self.channels.set_server(state)
        self.radio.set_live(state.link is PttLink.CONNECTED)
        self.radio.set_rf_linked(state.link is PttLink.CONNECTED and self.ctx.is_rf_linked(state.server))
        self._refresh_status_pill()
        self._refresh_conn_label()
        shown = (state.link, state.error)
        if state.error and shown != self._ptt_shown and state.link in (PttLink.ERROR, PttLink.CONNECTED):
            from .channels_panel import error_text
            name = state.server.title if state.server else ""
            self.toast(_("Voice server {name}: {problem}").format(name=name, problem=error_text(state.error)))
        self._ptt_shown = shown

    def _on_ptt_notice(self, code: str) -> None:
        self.toast(_(NOTICES[code]) if code in NOTICES else code)

    def _mark_playing(self) -> None:
        p = self.ctx.ptt_state
        playing = {p.server.address} if p.link is PttLink.CONNECTED and p.server is not None else set()
        if playing != self.map.canvas.playing:
            self.map.canvas.playing = playing
            self.map.canvas.queue_draw()
            self.map.refresh_details()

    def _on_receiver(self, st: ReceiverState) -> None:
        self.receiver.update(st)
        self.finder.on_state(st)
        self._refresh_top()
        if (st.status, st.address, st.frequency_khz) != self._home_key:       # not on every level update
            self._home_key = (st.status, st.address, st.frequency_khz)
            self.home.on_state(st)
            self.home.refresh()
        if st.status is ReceiverStatus.CONNECTED and st.frequency_khz:
            self.dial.set_frequency(st.frequency_khz * 1000)
        elif self.ctx.spectrum_source.kind == "real":
            self.dial.stop_scan()                 # the receiver went away: nothing left to scan
        self._refresh_status_pill()
        live = st.status is ReceiverStatus.CONNECTED
        if live and st.rssi_dbm is not None:
            level, label = s_meter_dbm(st.rssi_dbm)
            self.header.set_signal(level, label, None, real=True)
        elif live and st.rssi_db is not None:
            # OpenWebRX: relative level; placed on the meter (-100…0 dB) but labelled in dB, not S units
            level = min(1.0, max(0.0, (st.rssi_db + 100) / 100))
            self.header.set_signal(level, f"{st.rssi_db:.0f} dB", None, real=True)
        self._refresh_conn_label()
        key = (live, st.address, st.frequency_khz, st.mode)
        if key != self._live_key:              # not on every S-meter update
            self._live_key = key
            self._update_live_marker(st if live else None)

    def _show_public_receivers(self) -> None:
        if self.ctx.map_live():
            self.ctx.refresh_map_data(force=True)
            return
        self.map.receivers_btn.set_sensitive(False)

        def failed(exc: BaseException) -> None:
            self.map.receivers_btn.set_sensitive(True)
            self.map.badge.set_tooltip_text(str(exc))
            self.toast(str(exc))
        if not self.ctx.load_directory(lambda _d: self.map.receivers_btn.set_sensitive(True), failed):
            self.map.receivers_btn.set_sensitive(True)

    def _on_directory(self, d) -> None:
        self._update_live_marker(self._live_state())
        self.map.set_real_receivers(len(self._directory_stations()))
        self.home.looked_up()

    def _directory_stations(self) -> list[Station]:
        d = self.ctx.directory
        if d is None:
            return []
        if self._dir_cache[0] is d:
            return self._dir_cache[1]
        stations = [Station(f"kiwi:{r.address}", r.info.name, StationKind.SDR, r.info.lat, r.info.lon,
                        r.info.location, "", r.info.users, r.info.antenna, r.info.users_max, r.address,
                        protocol=r.info.kind)
                for r in d.receivers if r.info.lat is not None and r.info.lon is not None]
        self._dir_cache = (d, stations)
        return stations

    def _on_servers_status(self, _status) -> None:
        self._update_live_marker(self._live_state())
        self._refresh_community()

    def _server_stations(self) -> list[Station]:
        """Voice servers with a known (approximate) position, with the last ping result."""
        out = []
        for srv in self.ctx.voice_servers():
            if srv.lat is None or srv.lon is None:
                continue
            st = self.ctx.server_status.get(srv.address)
            users, users_max = (st.users, st.max_users) if st is not None and st.online else (0, 0)
            out.append(Station(f"voice:{srv.address}", srv.title, StationKind.PTT, srv.lat, srv.lon, srv.city,
                               srv.country, users, srv.description, users_max, srv.address,
                               protocol=srv.protocol.value, online=None if st is None else st.online))
        return out

    def _connect_station(self, station: Station) -> None:
        if station.kind is StationKind.PTT and station.address:
            srv = next((v for v in self.ctx.voice_servers() if v.address == station.address), None)
            if srv is not None:
                self._connect_server(srv, self.ctx.ensure_username(), "", False)
            return
        d = self.ctx.directory
        rx = next((r for r in d.receivers if r.address == station.address), None) if d else None
        if rx is None:
            return
        if rx.info.kind == "websdr":                 # closed browser protocol: Linux Waves cannot play it
            Gtk.UriLauncher.new(rx.address).launch(self, None, None, None)
            return
        if self._tab != "world_map":              # on the map the card above it shows the result: stay there
            self.select_tab("world_sdr")
        self.receiver.connect_to(rx)

    def _live_state(self) -> ReceiverState | None:
        st = self.ctx.receiver_state
        return st if st.status is ReceiverStatus.CONNECTED else None

    def _refresh_conn_label(self) -> None:
        parts = []
        p = self.ctx.ptt_state
        if p.link is PttLink.CONNECTED and p.server is not None:
            proto = "FRN" if p.server.protocol is Protocol.FRN else "Mumble"
            text = _("{proto}: {server} • {channel} • {n} online").format(proto=proto, server=p.server.title,
                                                                          channel=p.channel, n=p.users_online)
            if p.talking:
                text += " • " + _("talking: {names}").format(names=", ".join(p.talking[:3]))
            parts.append(text)
        elif p.link is PttLink.CONNECTING and p.server is not None:
            parts.append(_("Connecting to {server}…").format(server=p.server.title))
        st = self.ctx.receiver_state
        if st.status is ReceiverStatus.CONNECTED:
            name = st.info.name if st.info and st.info.name else st.address
            if st.info is not None and st.info.kind == "usb":
                parts.append(_("My antenna: {mhz:.4f} MHz {mode}").format(mhz=st.frequency_khz / 1000, mode=st.mode))
            elif st.info is not None and st.info.kind == "openwebrx":
                parts.append(_("OpenWebRX: receiving from {name} — {mhz:.4f} MHz {mode}").format(
                    name=name, mhz=st.frequency_khz / 1000, mode=st.mode))
            else:
                parts.append(_("KiwiSDR: receiving from {name} — {khz:.2f} kHz {mode}").format(
                    name=name, khz=st.frequency_khz, mode=st.mode))
        self._set_conn_text("   •   ".join(parts) if parts else
                            _("Demo mode: simulated server EU-AMS-01, no network connection") if self.demo else
                            _("Nothing is connected"))

    def _set_conn_text(self, text: str) -> None:
        self.conn_label.set_label(text)
        self.conn_label.set_tooltip_text(text)      # the label is shortened in narrow windows

    def toast(self, text: str) -> None:
        self._set_conn_text(text)

    def _update_live_marker(self, st: ReceiverState | None) -> None:
        real = self._directory_stations()
        if self.ctx.map_live():          # live map: real servers and receivers only, no demo stations or links
            servers = self._server_stations()
            stations, links = servers + real, []
            self.map.set_live(len(servers), len(real))
        else:
            # once real receivers are shown, the demo SDR markers go away (PTT stays demo)
            base = [s for s in self.ctx.stations if s.id != LIVE_STATION_ID
                    and not (real and s.kind is StationKind.SDR and not s.address)]
            stations, links = base + real, self.ctx.links
        picked = False
        if st is not None and st.info is not None and st.info.lat is not None and st.info.lon is not None:
            twin = next((s for s in real if self._same_receiver(s.address, st.address)), None)
            if twin is not None:                  # one marker for it, not two on top of each other
                stations.remove(twin)
                picked = self.map.canvas.selected == twin
            stations.append(Station(LIVE_STATION_ID, st.info.name or st.address, StationKind.SDR, st.info.lat,
                                    st.info.lon, st.info.location or st.address, "", 0,
                                    _("Connected receiver — real audio, {khz:.2f} kHz {mode}").format(
                                        khz=st.frequency_khz, mode=st.mode)))
        self.map.canvas.set_data(stations, links)
        if picked:
            self.map.canvas.select(stations[-1])
        else:
            self.map.refresh_details()

    @staticmethod
    def _same_receiver(address: str, key: str) -> bool:
        from modules.world_sdr.router import receiver_key
        try:
            return receiver_key(address) == key
        except ValueError:
            return False

    def _on_audio_level(self, lvl: AudioLevel) -> None:
        if lvl.source == "playback":
            self._playback_level = lvl.level
        elif lvl.source == "mic":
            self._mic_level = lvl.level

    def _on_tab(self, button: Gtk.ToggleButton, module_id: str) -> None:
        if not button.get_active():
            return
        self._tab = module_id
        self._show_tab()
        self.ctx.bus.publish(Topic.NAVIGATE, module_id)

    def _show_tab(self) -> None:
        module_id = self._tab
        self._refresh_top()
        listen = self.tab_buttons["world_sdr"]        # the finder is a page of Listen: keep that tab lit
        (listen.add_css_class if module_id == "find" else listen.remove_css_class)("lw-tab-parent")
        if module_id == "find":
            self.stack.set_visible_child_name("find")
            self.finder.shown()
        else:
            self.stack.set_visible_child_name(
                "home" if module_id == "world_sdr" and self._listen_page == "home" else
                "talk" if module_id == "world_ptt" and not self.demo else "dashboard")
            if module_id == "world_sdr":
                self.home.refresh()
            self.map.set_visible(module_id in ("world_ptt", "world_map"))
            self.receiver.set_visible(module_id == "world_sdr")
            self.dial.set_visible(module_id == "world_sdr")
            self._size_spectrum(module_id == "world_sdr")
            self.spectrum.set_demo_modes_visible(module_id != "world_sdr")

    def select_tab(self, module_id: str) -> None:
        self.tab_buttons[module_id].set_active(True)

    # ------------------------------------------------------------------ PTT keyboard + safety
    @staticmethod
    def _typing_widget(widget: Gtk.Widget | None) -> bool:
        while widget is not None:
            if isinstance(widget, (Gtk.Editable, Gtk.Text, Gtk.TextView)):
                return True
            widget = widget.get_parent()
        return False

    def _on_key_pressed(self, _c: Gtk.EventControllerKey, keyval: int, _code: int,
                        state: Gdk.ModifierType) -> bool:
        if keyval != Gdk.KEY_space or state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK):
            return False
        if self._typing_widget(self.get_focus()):
            return False
        if not self._can_talk() or not self._key_shown:
            return False                  # no TALK key on screen: Space presses the focused button, as anywhere else
        if not self._space_down:          # ignore auto-repeat
            self._space_down = True
            self.radio.ptt.held = True
            self._ptt_press()
        return True

    def _on_key_released(self, _c: Gtk.EventControllerKey, keyval: int, _code: int,
                         _state: Gdk.ModifierType) -> None:
        if keyval == Gdk.KEY_space and self._space_down:
            self._space_down = False
            self.radio.ptt.held = False
            self.ctx.radio.release()

    def _on_active_changed(self, *_a: object) -> None:
        if not self.is_active():
            self._release_talk()

    def _release_talk(self) -> None:
        self._space_down = False
        self.radio.ptt.held = False
        self.ctx.radio.force_release()

    def _on_close(self, *_a: object) -> bool:
        self.ctx.radio.force_release()
        s = self.ctx.settings
        s.window_maximized = self.is_maximized()
        if not s.window_maximized:
            w, h = self.get_default_size()
            s.window_width, s.window_height = w, h
        self.ctx.save_settings()
        for sub in self._subs:
            sub.cancel()
        for t in (self._meter_timer, self._uptime_timer, self._usb_timer):
            GLib.source_remove(t)
        return False

    # ------------------------------------------------------------------ demo animation
    def _animate_meters(self) -> bool:
        st = self.ctx.radio.state
        t = time.monotonic()
        a = self.ctx.audio
        rx = self.ctx.receiver_state.status is ReceiverStatus.CONNECTED
        joined = self.ctx.ptt_state.link is PttLink.CONNECTED
        self.now_meter.set_value(self._playback_level if rx or joined else 0.0)
        if not self.demo or joined:                                    # real levels only
            mic = (self.ctx.mic is not None and self.ctx.mic.running) or st is RadioState.TX
            self.radio.mic_meter.set_value(self._mic_level if mic else 0.0)
            self.radio.spk_meter.set_value(self._playback_level if rx or joined else 0.0)
            return GLib.SOURCE_CONTINUE
        voice = abs(math.sin(t * 7.3) * math.sin(t * 2.1)) * .8 + random.random() * .2
        if self.ctx.mic is not None and self.ctx.mic.running:
            self.radio.mic_meter.set_value(self._mic_level)            # real input level (read only)
        else:
            self.radio.mic_meter.set_value(voice * a.mic_level / 100 if st is RadioState.TX else 0.0)
        if rx:
            self.radio.spk_meter.set_value(self._playback_level)       # real received audio
        else:
            self.radio.spk_meter.set_value(voice * a.speaker_level / 100 if st is RadioState.RX else 0.0)
        return GLib.SOURCE_CONTINUE

    def _update_uptime(self) -> bool:
        m = int((time.monotonic() - self._started) // 60)
        self.uptime_label.set_label(_("Uptime: {h}h {m:02d}m").format(h=m // 60, m=m % 60))
        return GLib.SOURCE_CONTINUE


def theme_choices() -> list[tuple[str, str]]:
    return list(THEME_LABELS.items())
