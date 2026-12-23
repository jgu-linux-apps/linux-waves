"""The line at the top of Listen about the user's own USB receiver. Not there at all while none is plugged in.

It asks once where the antenna stands: that is not the place under "Near:", which may be any city in the world, and the
antenna hears only its own surroundings."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from core.i18n import _  # noqa: E402
from modules.world_sdr import rtlsdr  # noqa: E402
from modules.world_sdr.usb import INSTALL, explain  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

    from .listen_bar import ListenBar


class AntennaBar(Gtk.Box):
    def __init__(self, ctx: "AppContext", listen: "ListenBar") -> None:
        super().__init__(spacing=10, css_classes=["lw-panel", "lw-antenna"], visible=False)
        self.ctx, self.listen = ctx, listen
        self.append(Gtk.Image(icon_name="lw-yagi-symbolic", pixel_size=20, css_classes=["lw-ctrl-icon"]))
        self.text = Gtk.Label(xalign=0, hexpand=True, wrap=True, lines=3, ellipsize=3)
        self.append(self.text)
        self._action: Callable[[], None] = lambda: None
        self.button = Gtk.Button(css_classes=["lw-chip"], valign=Gtk.Align.CENTER, visible=False)
        self.button.connect("clicked", lambda _b: self._action())
        self.append(self.button)
        self.settings_btn = Gtk.Button(label=_("Other place…"), css_classes=["lw-chip"], valign=Gtk.Align.CENTER, visible=False,
                                       action_name="app.preferences")
        self.append(self.settings_btn)
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER, visible=False,
                                 tooltip_text=_("On: listen with your own antenna. Off: receivers on the internet."))
        self.switch.update_property([Gtk.AccessibleProperty.LABEL], [_("Listen with my own antenna")])
        self.switch.connect("notify::active", self._switched)
        self.append(self.switch)
        self.refresh()

    def refresh(self) -> None:
        ctx, s = self.ctx, self.ctx.settings
        self.set_visible(bool(ctx.usb_devices))
        if not ctx.usb_devices:
            return
        home, _name = self.listen.home()
        near = s.home_place
        model = ctx.usb_devices[min(s.usb_device, len(ctx.usb_devices) - 1)].title
        placed = s.antenna_lat is not None
        reach = ctx.usb_ready and placed and _in_reach(ctx, home)
        self.switch.set_visible(reach)
        self.settings_btn.set_visible(ctx.usb_ready and not placed)
        button, self._action = "", lambda: None
        if ctx.usb_problem:
            text = explain(ctx.usb_problem)
            if ctx.usb_problem == rtlsdr.LIBRARY:
                button, self._action = _("Copy the command"), lambda: self.get_clipboard().set(INSTALL)
        elif not placed:
            text = _("USB receiver found: {model}. Where does its antenna stand? It hears only its own surroundings.").format(
                model=model)
            if near and home is not None:
                button = _("Here: {place}").format(place=near)
                self._action = lambda: ctx.set_antenna_place(near, *home)
        elif reach:
            text = (_("My antenna: {place} • {model}. It needs no internet, and nobody can take it.") if s.usb_use else
                    _("My antenna ({model}) is off. The cards use receivers on the internet.")).format(
                        model=model, place=s.antenna_place)
        else:
            text = _("The chosen place ({near}) is out of reach of my antenna ({place}). The cards use receivers on the internet.").format(
                place=s.antenna_place, near=near or "?")
            button = _("Back to: {place}").format(place=s.antenna_place)
            self._action = lambda: self.listen.move_to(s.antenna_place, s.antenna_lat, s.antenna_lon)
        self.text.set_label(text)
        self.text.set_tooltip_text(text)
        self.button.set_visible(bool(button))
        self.button.set_label(button)
        if self.switch.get_active() != s.usb_use:
            self.switch.set_active(s.usb_use)

    def _switched(self, *_a: object) -> None:
        if self.switch.get_active() != self.ctx.settings.usb_use:
            self.ctx.settings.usb_use = self.switch.get_active()
            self.ctx.usb_changed()


def _in_reach(ctx: "AppContext", home: tuple[float, float] | None) -> bool:
    from modules.world_sdr.usb import antenna_receiver
    return antenna_receiver(0, ctx.usb_options(), home) is not None
