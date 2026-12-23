"""NOW PLAYING bar along the bottom of the window: what plays, whether somebody talks, the volume, Stop.

One source at a time: a web receiver or a voice server. The bar shows whichever is on; Play again goes back to the
last one, so stopping for a moment costs one click."""
from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GObject, Gtk  # noqa: E402

from core.i18n import _  # noqa: E402


class NowCard(Gtk.Box):
    def __init__(self, on_connect: Callable[[], None], on_disconnect: Callable[[], None]) -> None:
        super().__init__(spacing=14, css_classes=["lw-panel", "lw-now-card"])
        self.icon = Gtk.Image(icon_name="media-playback-stop-symbolic", css_classes=["lw-now-icon"],
                              valign=Gtk.Align.CENTER)
        self.append(self.icon)
        texts = Gtk.Box(spacing=18, homogeneous=True, hexpand=True, valign=Gtk.Align.CENTER)
        self.col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        self.caption = Gtk.Label(xalign=0, css_classes=["lw-now-caption"], ellipsize=3)
        self.title = Gtk.Label(xalign=0, css_classes=["lw-now-title"], ellipsize=3)
        self.detail = Gtk.Label(xalign=0, css_classes=["lw-now-detail"], ellipsize=3)
        for w in (self.caption, self.title, self.detail):
            self.col.append(w)
        texts.append(self.col)
        # middle: is it silent or broken? The panel's message line joins it below (receiver_panel.py)
        self.mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, valign=Gtk.Align.CENTER)
        self.hearing = Gtk.Label(xalign=0, css_classes=["lw-now-hearing"], ellipsize=3, visible=False)
        self.mid.append(self.hearing)
        self.meter: Gtk.Widget | None = None              # added by the window, which knows the palette
        texts.append(self.mid)
        self.append(texts)
        self.sound = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        self.append(self.sound)
        self.actions = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        self.append(self.actions)
        self.connect_btn = Gtk.Button(label=_("Play again"), css_classes=["lw-connect-btn", "lw-now-btn"],
                                      valign=Gtk.Align.CENTER,
                                      tooltip_text=_("Connects again to what you listened to last"))
        self.connect_btn.connect("clicked", lambda _b: on_connect())
        self.stop_btn = Gtk.Button(label=_("Stop"), css_classes=["lw-stop-btn", "lw-now-btn"],
                                   valign=Gtk.Align.CENTER,
                                   tooltip_text=_("Stops the sound and leaves the receiver or voice server"))
        self.stop_btn.connect("clicked", lambda _b: on_disconnect())
        self.append(self.connect_btn)
        self.append(self.stop_btn)
        self.show_state(live=False, busy=False, caption="", title="", can_connect=False)

    def add_sound(self, meter: Gtk.Widget, volume: Gtk.Adjustment, hush: Gtk.Switch, follow: Gtk.CheckButton) -> None:
        """The level meter and the listener's sound settings. They share their state with the originals in the Talk
        column and in the station list, so the two places can never disagree."""
        self.meter = meter
        meter.set_visible(False)
        self.mid.insert_child_after(meter, self.hearing)
        self.volume = Gtk.Scale(adjustment=volume, width_request=110, css_classes=["lw-scale"],
                                tooltip_text=_("Linux Waves playback volume (system volume is not changed)"))
        self.sound.append(self.volume)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=10, margin_bottom=10,
                      margin_start=10, margin_end=10)
        box.append(Gtk.Label(label=_("Volume"), xalign=0, css_classes=["lw-row-name"]))
        box.append(Gtk.Scale(adjustment=volume, width_request=240, css_classes=["lw-scale"]))
        self.hush = Gtk.CheckButton(label=_("Quieter receiver hiss"), tooltip_text=hush.get_tooltip_text())
        self.follow = Gtk.CheckButton(label=_("Follow the voice"), tooltip_text=_(
            "When your channel is quiet, moves to another one of the same kind where somebody is talking"))
        both = GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE
        hush.bind_property("active", self.hush, "active", both)
        follow.bind_property("active", self.follow, "active", both)
        box.append(self.hush)
        box.append(self.follow)
        self.sound_btn = Gtk.MenuButton(icon_name="audio-volume-high-symbolic", css_classes=["lw-overlay-btn"],
                                        valign=Gtk.Align.CENTER, popover=Gtk.Popover(child=box),
                                        tooltip_text=_("Sound"))
        self.sound.prepend(self.sound_btn)

    def set_hearing(self, kind: str, text: str) -> None:
        if text == self.hearing.get_label():
            return
        self.hearing.set_label(text)
        self.hearing.set_tooltip_text(text or None)
        self.hearing.set_visible(bool(text))
        self.hearing.set_css_classes(["lw-now-hearing", *([kind] if kind else [])])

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
        if self.meter is not None:
            self.meter.set_visible(live)
        self.stop_btn.set_sensitive(live or busy)
        self.connect_btn.set_sensitive(can_connect and not live and not busy)
        self.stop_btn.set_visible(live or busy)            # one of the two makes sense at a time
        self.connect_btn.set_visible(can_connect and not live and not busy)
