"""\"Near: Gdańsk\": the place distances are measured from, with a small form to change it."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from core.i18n import _  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext


class PlaceButton(Gtk.MenuButton):
    def __init__(self, ctx: "AppContext", on_place: Callable[[str], bool]) -> None:
        super().__init__(css_classes=["lw-chip"],
                         tooltip_text=_("The place whose radio you want to hear: your own, or any city in the world"))
        self.ctx, self._on_place = ctx, on_place
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8, margin_bottom=8,
                      margin_start=8, margin_end=8)
        self.entry = Gtk.Entry(placeholder_text=_("any city in the world (Enter)"), width_chars=26)
        self.entry.connect("activate", lambda _e: self._entered())
        box.append(self.entry)
        self.note = Gtk.Label(css_classes=["lw-label-dim"], xalign=0, wrap=True, max_width_chars=34,
                              label=_("Not every town is known: a bigger city nearby works too."))
        box.append(self.note)
        self.set_popover(Gtk.Popover(child=box))
        self.refresh()

    def _entered(self) -> None:
        if self._on_place(self.entry.get_text()):
            self.popdown()
        else:
            self.note.set_label(_("not found – try a bigger city nearby or an airport code (GDN)"))

    def refresh(self) -> None:
        from .listen_dialog import home_of
        s = self.ctx.settings
        self.set_label(s.home_place or _("set your place"))
        self.entry.set_text(s.home_place)
        _home, place = home_of(self.ctx)
        if not s.home_place and place:
            self.set_tooltip_text(_("Now: {place}").format(place=place))
