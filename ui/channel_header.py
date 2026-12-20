"""Strip above the map: current channel, S-meter and demo link statistics."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import Channel  # noqa: E402

from .palette import Palette  # noqa: E402
from .widgets import SMeter  # noqa: E402


class ChannelHeader(Gtk.Box):
    def __init__(self, palette: Palette) -> None:
        super().__init__(spacing=0, css_classes=["lw-panel"])
        left = Gtk.Box(spacing=14, margin_start=16, margin_end=16, margin_top=10, margin_bottom=10)
        left.append(Gtk.Image(icon_name="lw-signal-symbolic", css_classes=["lw-bars-icon"],
                              valign=Gtk.Align.CENTER))
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        col.append(Gtk.Label(label=_("CURRENT CHANNEL"), xalign=0, css_classes=["lw-caps"]))
        self.name = Gtk.Label(label=_("—"), xalign=0, css_classes=["lw-channel-name"])
        col.append(self.name)
        self.desc = Gtk.Label(label=_(""), xalign=0, css_classes=["lw-channel-desc"])
        col.append(self.desc)
        left.append(col)
        self.append(left)
        self.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL, css_classes=["lw-sep"],
                                  margin_top=12, margin_bottom=12))

        mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_start=16, margin_end=16, margin_top=10,
                      margin_bottom=8, hexpand=True)
        cap = Gtk.Box(spacing=8)
        cap.append(Gtk.Label(label=_("SIGNAL STRENGTH"), xalign=0, css_classes=["lw-caps"]))
        self.s_source = Gtk.Label(label=_("DEMO"), css_classes=["lw-demo-tag"], valign=Gtk.Align.CENTER,
                                  tooltip_text=_("Simulated value: no receiver is connected."))
        cap.append(self.s_source)
        mid.append(cap)
        row = Gtk.Box(spacing=14)
        self.smeter = SMeter(palette)
        row.append(self.smeter)
        self.s_value = Gtk.Label(label=_("S9+"), css_classes=["lw-smeter-value"], valign=Gtk.Align.END,
                                 width_chars=4, xalign=1)
        row.append(self.s_value)
        mid.append(row)
        self.append(mid)
        self.stats_sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL, css_classes=["lw-sep"],
                                       margin_top=12, margin_bottom=12)
        self.append(self.stats_sep)

        self.stats_box = stats = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=16, margin_end=16,
                        valign=Gtk.Align.CENTER)
        self.stations = self._stat(stats, "system-users-symbolic", _("ACTIVE STATIONS:"), "0", green=True)
        self.latency = self._stat(stats, "document-open-recent-symbolic", _("LATENCY:"), "— ms")
        self.server = self._stat(stats, "lw-server-symbolic", _("SERVER:"), "EU-AMS-01")
        self.append(stats)
        self.set_tooltip_text(_("Channel values are demonstration data. The S-meter shows the real signal "
                                "while a web receiver is connected."))

    @staticmethod
    def _stat(parent: Gtk.Box, icon: str, label: str, value: str, green: bool = False) -> Gtk.Label:
        row = Gtk.Box(spacing=8)
        img = Gtk.Image(icon_name=icon, css_classes=["lw-stat-icon"] + (["green"] if green else []))
        row.append(img)
        row.append(Gtk.Label(label=label, css_classes=["lw-stat"]))
        v = Gtk.Label(label=value, css_classes=["lw-stat", "lw-stat-value"] + (["green"] if green else []))
        row.append(v)
        parent.append(row)
        return v

    def set_channel(self, channel: Channel) -> None:
        self.name.set_label(channel.name)
        self.desc.set_label(channel.description)
        self.stations.set_label(str(channel.users))

    def set_signal(self, level: float, label: str, latency_ms: int | None, real: bool = False) -> None:
        """real=True only for a value measured by a connected receiver; demo values are tagged DEMO."""
        self.smeter.set_level(level)
        self.s_value.set_label(label)
        self.s_source.set_label(_("REAL") if real else _("DEMO"))
        self.s_source.set_tooltip_text(_("Measured by the connected receiver.") if real
                                       else _("Simulated value: no receiver is connected."))
        (self.s_source.add_css_class if real else self.s_source.remove_css_class)("live")
        (self.s_value.remove_css_class if real else self.s_value.add_css_class)("demo")
        if latency_ms is not None:
            self.latency.set_label(_("{ms} ms").format(ms=latency_ms))

    def set_palette(self, palette: Palette) -> None:
        self.smeter.set_palette(palette)
