"""NOW PLAYING card at the top of the centre (v0.0.9): what plays, where it comes from, Connect and Disconnect.

One source at a time: a web receiver or a voice server. The card shows whichever is on; Connect goes back to the
last one, so stopping for a moment costs one click."""
from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from core.i18n import _  # noqa: E402


class NowCard(Gtk.Box):
    def __init__(self, on_connect: Callable[[], None], on_disconnect: Callable[[], None]) -> None:
        super().__init__(spacing=14, css_classes=["lw-panel", "lw-now-card"])
        self.icon = Gtk.Image(icon_name="media-playback-stop-symbolic", css_classes=["lw-now-icon"],
                              valign=Gtk.Align.CENTER)
        self.append(self.icon)
        self.col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        self.caption = Gtk.Label(xalign=0, css_classes=["lw-now-caption"], ellipsize=3)
        self.title = Gtk.Label(xalign=0, css_classes=["lw-now-title"], ellipsize=3)
        self.detail = Gtk.Label(xalign=0, css_classes=["lw-now-detail"], ellipsize=3)
        for w in (self.caption, self.title, self.detail):
            self.col.append(w)
        self.append(self.col)
        self.actions = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        self.append(self.actions)
        buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.CENTER, homogeneous=True)
        self.connect_btn = Gtk.Button(label=_("Connect"), css_classes=["lw-connect-btn", "lw-now-btn"],
                                      tooltip_text=_("Connects again to what you listened to last"))
        self.connect_btn.connect("clicked", lambda _b: on_connect())
        self.stop_btn = Gtk.Button(label=_("Disconnect"), css_classes=["lw-stop-btn", "lw-now-btn"],
                                   tooltip_text=_("Stops the sound and leaves the receiver or voice server"))
        self.stop_btn.connect("clicked", lambda _b: on_disconnect())
        buttons.append(self.connect_btn)
        buttons.append(self.stop_btn)
        self.append(buttons)

    def show_state(self, *, live: bool, busy: bool, caption: str, title: str, detail: str = "",
                   can_connect: bool = True) -> None:
        self.icon.set_from_icon_name("media-playback-start-symbolic" if live else
                                     "content-loading-symbolic" if busy else "media-playback-stop-symbolic")
        (self.add_css_class if live else self.remove_css_class)("on")
        self.caption.set_label(caption)
        self.title.set_label(title)
        self.title.set_tooltip_text(title)
        self.detail.set_label(detail)
        self.detail.set_visible(bool(detail))
        self.stop_btn.set_sensitive(live or busy)
        self.connect_btn.set_sensitive(can_connect and not live and not busy)
