"""Who is in the room with you (v0.0.12): a name and what they do now; green bars move beside the one who talks."""
from __future__ import annotations

import math

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from core.i18n import _  # noqa: E402
from core.models import User, UserStatus  # noqa: E402

from .channels_panel import MAX_USERS  # noqa: E402
from .palette import Palette  # noqa: E402
from .scenes import Moving  # noqa: E402

BARS = (1.0, .55, .8, .4, .95, .6)


class TalkBars(Moving):
    def __init__(self, palette: Palette) -> None:
        super().__init__(palette)
        self.set_content_width(40)
        self.set_content_height(20)
        self.set_valign(Gtk.Align.CENTER)

    def step(self, dt: float) -> None:
        self.t += dt
        self.queue_draw()

    def draw(self, cr: cairo.Context, _w: int, h: int) -> None:
        cr.set_source_rgb(*self.palette["green"])
        for i, top in enumerate(BARS):
            size = h * top * (.25 + .75 * abs(math.sin(self.t * 4.5 + i * 1.3)))
            cr.rectangle(i * 7, (h - size) / 2, 4, size)
        cr.fill()


class PeopleList(Gtk.Box):
    def __init__(self, palette: Palette) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=["lw-panel"], vexpand=True)
        self.palette = palette
        self._key: tuple | None = None
        self.append(Gtk.Label(label=_("Who is here"), xalign=0, css_classes=["lw-home-sub"], margin_start=16,
                              margin_top=12, margin_bottom=4))
        self.list = Gtk.ListBox(css_classes=["lw-list"], selection_mode=Gtk.SelectionMode.NONE, margin_bottom=6)
        self.append(Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, min_content_height=90,
                                       child=self.list))

    def set_palette(self, palette: Palette) -> None:
        self.palette = palette
        self._key = None                     # the next roster draws the bars anew

    def set_users(self, users: list[User], me: str) -> None:
        key = (tuple(users[:MAX_USERS]), me)
        if key == self._key:
            return
        self._key = key
        while (row := self.list.get_row_at_index(0)) is not None:
            self.list.remove(row)
        for u in sorted(users[:MAX_USERS], key=lambda u: u.status is UserStatus.IDLE):      # who talks is on top
            self.list.append(self._row(u, u.callsign == me))

    def _row(self, u: User, mine: bool) -> Gtk.ListBoxRow:
        talks = u.status is not UserStatus.IDLE
        doing = (_("you are talking") if mine else _("talking now")) if talks else \
            _("you are listening") if mine else _("listening")
        name = _("{name} (you)").format(name=u.callsign) if mine else u.callsign
        box = Gtk.Box(spacing=10, margin_start=12, margin_end=12, margin_top=5, margin_bottom=5)
        box.append(Gtk.Label(label=(u.callsign.strip()[:1] or "?").upper(), css_classes=["lw-avatar"],
                             valign=Gtk.Align.CENTER))
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        texts.append(Gtk.Label(label=name, xalign=0, ellipsize=3, css_classes=["lw-row-name"], tooltip_text=u.country or None))
        texts.append(Gtk.Label(label=doing, xalign=0, css_classes=["lw-small", "lw-ok" if talks else "lw-label-dim"]))
        box.append(texts)
        if talks:
            box.append(TalkBars(self.palette))
        row = Gtk.ListBoxRow(child=box, activatable=False)
        row.doing = doing
        row.update_property([Gtk.AccessibleProperty.LABEL], [f"{name}, {doing}"])
        return row

    def rows(self) -> list[Gtk.ListBoxRow]:
        out, i = [], 0
        while (row := self.list.get_row_at_index(i)) is not None:
            out.append(row)
            i += 1
        return out
