"""The cards of the Listen and Talk pages (v0.0.12): a moving picture, a title, a status line in plain words, one large
button and a few rows; and the large tiles below them."""
from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .palette import Palette  # noqa: E402
from .scenes import Scene  # noqa: E402

SCENE_MIN, SCENE_NATURAL = 74, 128       # a 700 px window has no room for the full height
GOOD, BAD, OFF = "good", "bad", "off"


class SceneCard(Gtk.Box):
    def __init__(self, scene: str, palette: Palette, title: str, about: str, icon: str = "") -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, hexpand=True,
                         css_classes=["lw-panel", "lw-home-card"])
        self.about = about
        self.scene = Scene(scene, palette, SCENE_NATURAL, SCENE_MIN)
        self.append(self.scene)
        head = Gtk.Box(spacing=10)
        if icon:
            head.append(Gtk.Image(icon_name=icon, pixel_size=24, css_classes=["lw-ctrl-icon"]))
        head.append(Gtk.Label(label=title, xalign=0, hexpand=True, ellipsize=3, css_classes=["lw-home-title"],
                              tooltip_text=about))
        self.append(head)
        # always the same height, so that the buttons of the three cards stay in one line
        status = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, height_request=42)
        self.state_row = Gtk.Box(spacing=5, visible=False)
        self.state = Gtk.Label(xalign=0, css_classes=["lw-state"])
        self.state_row.append(self.state)
        self.where = Gtk.Label(xalign=0, ellipsize=3)
        self.state_row.append(self.where)
        status.append(self.state_row)
        self.detail = Gtk.Label(xalign=0, yalign=0, wrap=True, lines=2, ellipsize=3, width_chars=20,
                                css_classes=["lw-label-dim", "lw-card-detail"])
        status.append(self.detail)
        self.append(status)
        self.play_btn = Gtk.Button(css_classes=["lw-connect-btn", "lw-home-play"])
        self.append(self.play_btn)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["lw-list", "lw-home-list"])
        self.append(Gtk.ScrolledWindow(child=self.list, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True,
                                       min_content_height=60))
        self.set_state("", "", detail=about)

    def set_state(self, kind: str, word: str, where: str = "", detail: str = "") -> None:
        """``kind``: GOOD (green), BAD (amber), OFF (grey). No word: only the dim line."""
        self.state_row.set_visible(bool(word))
        self.state.set_label(f"● {word}")
        self.state.set_css_classes(["lw-state", *([kind] if kind else [])])
        self.where.set_label(where)
        self.detail.set_lines(1 if word else 2)
        self.detail.set_label(detail)
        self.detail.set_tooltip_text(detail or None)

    def set_button(self, label: str, quiet: bool = False) -> None:
        self.play_btn.set_label(label)
        self.play_btn.set_css_classes(["lw-chip" if quiet else "lw-connect-btn", "lw-home-play"])

    def clear(self) -> None:
        while (row := self.list.get_row_at_index(0)) is not None:
            self.list.remove(row)

    def add_row(self, name: str, side: str = "", side_class: str = "", note: str = "", active: bool = True,
                tip: str = "") -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow(activatable=active, tooltip_text=tip or None)
        box = Gtk.Box(spacing=8, margin_start=4, margin_end=4, margin_top=7, margin_bottom=7)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        texts.append(Gtk.Label(label=name, xalign=0, ellipsize=3, css_classes=["lw-row-name"]))
        if note:
            texts.append(Gtk.Label(label=note, xalign=0, ellipsize=3, css_classes=["lw-small", "lw-warn"]))
        box.append(texts)
        row.side = Gtk.Label(valign=Gtk.Align.CENTER)
        box.append(row.side)
        row.set_child(box)
        if not active:
            row.add_css_class("lw-off")
        set_side(row, side, side_class)
        row.update_property([Gtk.AccessibleProperty.LABEL], [", ".join(x for x in (name, note, side) if x)])
        self.list.append(row)
        return row


def set_side(row: Gtk.ListBoxRow, text: str, css: str = "") -> None:
    """The word at the right end of a row; called several times a second, so only real changes."""
    if row.side.get_label() != text or not row.side.has_css_class(css or "lw-label-dim"):
        row.side.set_label(text)
        row.side.set_visible(bool(text))
        row.side.set_css_classes(["lw-small", css or "lw-label-dim"])


def big_tile(icon: str, title: str, about: str, action: Callable[[], None], tip: str = "") -> Gtk.Button:
    box = Gtk.Box(spacing=10)
    box.append(Gtk.Image(icon_name=icon, pixel_size=36, css_classes=["lw-ctrl-icon"]))
    texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
    texts.append(Gtk.Label(label=title, xalign=0, ellipsize=3, css_classes=["lw-big-title"]))
    texts.append(Gtk.Label(label=about, xalign=0, ellipsize=3, css_classes=["lw-label-dim", "lw-small"]))
    box.append(texts)
    box.append(Gtk.Image(icon_name="media-playback-start-symbolic", pixel_size=16, css_classes=["lw-ctrl-icon"]))
    b = Gtk.Button(child=box, css_classes=["lw-big-tile"], hexpand=True, tooltip_text=tip or f"{title}\n{about}")
    b.update_property([Gtk.AccessibleProperty.LABEL], [f"{title}: {about}"])
    b.connect("clicked", lambda _b: action())
    return b
