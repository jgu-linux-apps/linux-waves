"""Right column: TX status, the PTT key, demo level meters and demo audio controls."""
from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import AudioSettings, RadioState  # noqa: E402

from .palette import Palette  # noqa: E402
from .widgets import LevelMeter, PTTButton  # noqa: E402

TX_LABEL = {RadioState.IDLE: N_("TX READY"), RadioState.RX: N_("RX • RECEIVING"),
            RadioState.TX: N_("TX • ON AIR (DEMO)"), RadioState.OFFLINE: N_("OFFLINE")}
LIVE_TX_LABEL = {**TX_LABEL, RadioState.TX: N_("TX • TALKING")}
RF_TX_LABEL = {**TX_LABEL, RadioState.TX: N_("TX • ON AIR VIA RADIO GATEWAYS")}
HINT_DEMO = N_("or hold Space • demo: nothing is transmitted")
HINT_LIVE = N_("or hold Space • your voice goes to the voice server")


class RadioPanel(Gtk.Box):
    def __init__(self, palette: Palette, audio: AudioSettings, on_press: Callable[[], None],
                 on_release: Callable[[], None], on_audio: Callable[[AudioSettings], None],
                 on_mic_monitor: Callable[[bool], bool] | None = None, mic_monitor: bool = False,
                 live_audio: bool = False) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._audio = audio
        self._on_audio = on_audio
        self._on_mic_monitor = on_mic_monitor

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["lw-panel"])
        self.tx_pill = Gtk.Box(spacing=8, css_classes=["lw-tx-pill", "idle"], halign=Gtk.Align.CENTER,
                               margin_top=12)
        self.tx_pill.append(Gtk.Box(css_classes=["lw-dot"], valign=Gtk.Align.CENTER))
        self.tx_label = Gtk.Label(label=_(TX_LABEL[RadioState.IDLE]))
        self.tx_pill.append(self.tx_label)
        card.append(self.tx_pill)
        self.ptt = PTTButton(palette, on_press, on_release)
        self.ptt.set_margin_top(4)
        card.append(self.ptt)
        card.append(Gtk.Label(label=_("Hold to transmit"), css_classes=["lw-hint"]))
        self._live = False
        self._rf = False
        self.hint = Gtk.Label(label=_(HINT_DEMO), css_classes=["lw-hint-sub"], wrap=True,
                              justify=Gtk.Justification.CENTER, margin_start=12, margin_end=12)
        card.append(self.hint)
        card.append(Gtk.Separator(css_classes=["lw-sep"], margin_start=14, margin_end=14))
        meters = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=16, margin_end=16,
                         margin_bottom=14)
        self.mic_meter = self._meter(meters, palette, _("MICROPHONE"), "audio-input-microphone-symbolic", "green")
        self.spk_meter = self._meter(meters, palette, _("SPEAKERS"), "audio-volume-high-symbolic", "accent")
        card.append(meters)
        self.append(card)

        ac = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, css_classes=["lw-panel"], vexpand=True)
        ac.append(Gtk.Label(label=_("AUDIO CONTROL"), xalign=0, css_classes=["lw-panel-title"], margin_start=16,
                            margin_top=12, margin_bottom=8))
        ac.append(Gtk.Separator(css_classes=["lw-sep"]))
        grid = Gtk.Grid(column_spacing=12, row_spacing=12, margin_start=16, margin_end=16, margin_top=12,
                        margin_bottom=8)
        self.mic_scale, self.mic_pct = self._slider(grid, 0, "audio-input-microphone-symbolic", audio.mic_level,
                                                    _("Talk gain on voice servers (the system microphone level is not changed)"))
        self.spk_scale, self.spk_pct = self._slider(grid, 1, "audio-volume-high-symbolic", audio.speaker_level,
                                                    _("Linux Waves playback volume (system volume is not changed)")
                                                    if live_audio else
                                                    _("Speaker level (demo, no device is changed)"))
        self.noise = self._switch(grid, 2, "lw-noise-gate-symbolic", _("Noise Gate"), audio.noise_gate)
        self.echo = self._switch(grid, 3, "lw-echo-symbolic", _("Echo Cancel"), audio.echo_cancel)
        self.monitor = self._switch(grid, 4, "audio-input-microphone-symbolic", _("Mic level monitor"), mic_monitor,
                                    tip=_("Shows the real microphone level. Read only: nothing is recorded, "
                                          "stored or sent."), notify=False)
        self.monitor.set_sensitive(on_mic_monitor is not None and live_audio)
        self.hush = self._switch(grid, 5, "audio-volume-low-symbolic", _("Quieter receiver hiss"), audio.receiver_hush,
                                 tip=_("Between calls on a web receiver the hiss is played much quieter. A station that "
                                       "speaks is played at full volume. Only your playback changes: nothing is "
                                       "sent to the receiver."))
        self.monitor.connect("notify::active", self._monitor_toggled)
        ac.append(grid)
        ac.append(Gtk.Label(label=_("Noise Gate and Echo Cancel act on your voice when you talk on a voice "
                                    "server. Quieter receiver hiss acts only on what you hear. System audio "
                                    "settings are never changed."),
                            xalign=0, css_classes=["lw-note"], margin_start=16, margin_end=16, margin_bottom=12,
                            wrap=True))
        self.append(ac)

    @staticmethod
    def _meter(parent: Gtk.Box, palette: Palette, title: str, icon: str, color: str) -> LevelMeter:
        parent.append(Gtk.Label(label=title, xalign=0, css_classes=["lw-meter-label"], margin_top=6))
        row = Gtk.Box(spacing=10)
        row.append(Gtk.Image(icon_name=icon, css_classes=["lw-label-dim"]))
        m = LevelMeter(palette, color)
        m.set_tooltip_text(_("Real level when the monitor or a receiver is on; otherwise a demo animation"))
        row.append(m)
        parent.append(row)
        return m

    def _slider(self, grid: Gtk.Grid, row: int, icon: str, value: int, tip: str) -> tuple[Gtk.Scale, Gtk.Label]:
        grid.attach(Gtk.Image(icon_name=icon, css_classes=["lw-ctrl-icon"]), 0, row, 1, 1)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        scale.set_value(value)
        scale.set_hexpand(True)
        scale.add_css_class("lw-scale")
        scale.set_tooltip_text(tip)
        grid.attach(scale, 1, row, 1, 1)
        pct = Gtk.Label(label=f"{value}%", xalign=1, css_classes=["lw-pct"])
        grid.attach(pct, 2, row, 1, 1)
        scale.connect("value-changed", self._changed)
        return scale, pct

    def _switch(self, grid: Gtk.Grid, row: int, icon: str, label: str, active: bool, tip: str | None = None,
                notify: bool = True) -> Gtk.Switch:
        grid.attach(Gtk.Image(icon_name=icon, css_classes=["lw-ctrl-icon"]), 0, row, 1, 1)
        grid.attach(Gtk.Label(label=label, xalign=0, css_classes=["lw-ctrl-label"], wrap=True, hexpand=True),
                    1, row, 1, 1)
        sw = Gtk.Switch(active=active, css_classes=["lw-switch"], halign=Gtk.Align.END, valign=Gtk.Align.CENTER)
        sw.set_tooltip_text(tip or _("{label}: applied to your voice on voice servers").format(label=label))
        if notify:
            sw.connect("notify::active", self._changed)
        grid.attach(sw, 2, row, 1, 1)
        return sw

    def _changed(self, *_a: object) -> None:
        a = self._audio
        a.mic_level = int(self.mic_scale.get_value())
        a.speaker_level = int(self.spk_scale.get_value())
        a.noise_gate = self.noise.get_active()
        a.echo_cancel = self.echo.get_active()
        a.receiver_hush = self.hush.get_active()
        self.mic_pct.set_label(f"{a.mic_level}%")
        self.spk_pct.set_label(f"{a.speaker_level}%")
        self._on_audio(a)

    def _monitor_toggled(self, sw: Gtk.Switch, _p: object) -> None:
        if self._on_mic_monitor is None:
            return
        running = self._on_mic_monitor(sw.get_active())
        if sw.get_active() and not running:
            sw.set_active(False)             # no microphone: switch back instead of showing a fake level
            sw.set_tooltip_text(_("No microphone available"))

    def set_state(self, state: RadioState) -> None:
        self.ptt.set_state(state)
        self._state = state
        labels = (RF_TX_LABEL if self._rf else LIVE_TX_LABEL) if self._live else TX_LABEL
        self.tx_label.set_label(_(labels[state]))
        for c in ("idle", "rx", "tx", "offline"):
            self.tx_pill.remove_css_class(c)
        self.tx_pill.add_css_class(state.value.lower())

    def set_live(self, live: bool) -> None:
        """Connected to a real voice server (or back to demo)."""
        self._live = live
        self.hint.set_label(_(HINT_LIVE if live else HINT_DEMO))
        self.set_state(getattr(self, "_state", RadioState.IDLE))

    def set_rf_linked(self, rf: bool) -> None:
        """Connected server relays voice to radio gateways: say so on the pill and in the hint."""
        self._rf = rf
        self.tx_pill.set_tooltip_text(_("This server is linked to radio: while you hold TALK your voice can "
                                        "be retransmitted on the air.") if rf else None)
        self.set_state(getattr(self, "_state", RadioState.IDLE))

    def set_palette(self, palette: Palette) -> None:
        for w in (self.ptt, self.mic_meter, self.spk_meter):
            w.set_palette(palette)
