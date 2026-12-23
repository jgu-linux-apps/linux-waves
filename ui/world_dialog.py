"""WORLD RADIO: the short-wave broadcasts on the air now, and the next ones. A click plays one."""
from __future__ import annotations

import gettext
from collections.abc import Callable
from datetime import datetime, timezone
from functools import lru_cache

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import _, current_language  # noqa: E402
from modules.world_sdr import shortwave  # noqa: E402
from modules.world_sdr.languages import understood  # noqa: E402
from modules.world_sdr.shortwave import Programme  # noqa: E402

NOW_ROWS, LATER_ROWS = 14, 6


def language_text(p: Programme) -> str:
    """'in English', or 'language: Hindi' for the many without a phrase of their own."""
    if p.language in shortwave.PHRASES:
        return _(p.language)
    phrases = {code: phrase for phrase, code in shortwave.PHRASES.items()}
    if p.language in phrases:
        return _(phrases[p.language])
    names = gettext.translation("iso_639-3", languages=[current_language()], fallback=True)       # package iso-codes
    known = shortwave.languages()
    return _("language: {name}").format(name=", ".join(names.gettext(known[c][0]) if c in known else c
                                                       for c in p.language.split(",")))


@lru_cache(maxsize=8)
def for_place(home: tuple[float, float] | None) -> tuple[Programme, ...]:
    """The broadcasts worth trying at the user's place."""
    if home is None:
        return shortwave.PROGRAMMES
    return shortwave.programmes(home, understood(list(GLib.get_language_names()), home))


class WorldDialog(Adw.Dialog):
    def __init__(self, on_play: Callable[[Programme], None], on_band: Callable[[], None],
                 now: datetime | None = None, rows: tuple[Programme, ...] = shortwave.PROGRAMMES) -> None:
        super().__init__(title=_("World radio"), content_width=560, content_height=620)
        now = now or datetime.now(timezone.utc)
        page = Adw.PreferencesPage()
        self.rows: list[Adw.ActionRow] = []
        self.next_rows: list[Adw.ActionRow] = []

        group = Adw.PreferencesGroup(title=_("On the air now"))
        playing = shortwave.once(shortwave.on_air(now, rows), NOW_ROWS)
        if playing:
            group.set_description(_("Stations from far away: hiss and fading are normal. If one is silent, try another."))
        elif shortwave.in_season(now):
            group.set_description(_("Nothing from the list is on the air at this hour."))
        else:
            group.set_description(_("The station list was made for the winter of 2026/27 and is out of date. A newer version "
                                    "of the app may have a new one."))
        for p, end in playing:
            row = self._row(p, _("until {time}").format(time=f"{end.astimezone():%H:%M}"))
            row.add_suffix(Gtk.Image(icon_name="media-playback-start-symbolic", css_classes=["lw-ctrl-icon"]))
            row.set_activatable(True)
            row.connect("activated", lambda _r, p=p: (self.close(), on_play(p)))
            self.rows.append(row)
            group.add(row)
        page.add(group)

        soon = shortwave.once(shortwave.later(now, rows=rows), LATER_ROWS)
        if soon:
            group = Adw.PreferencesGroup(title=_("Later"))
            for p, start in soon:
                row = self._row(p, _("from {time}").format(time=f"{start.astimezone():%H:%M}"))
                row.set_sensitive(False)
                self.next_rows.append(row)
                group.add(row)
            page.add(group)

        group = Adw.PreferencesGroup(description=_("Schedule: {source}. Whether a station can be heard depends on "
                                                   "the hour and the weather in space.").format(source=shortwave.SOURCE))
        self.band_row = Adw.ActionRow(title=_("Look for stations yourself"), activatable=True,
                                      subtitle=_("Opens the spectrum. Every bright line is a station: click it to hear it."))
        self.band_row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.band_row.connect("activated", lambda _r: (self.close(), on_band()))
        group.add(self.band_row)
        page.add(group)

        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)

    @staticmethod
    def _row(p: Programme, when: str) -> Adw.ActionRow:
        row = Adw.ActionRow(title=GLib.markup_escape_text(_(p.name)), subtitle=GLib.markup_escape_text(f"{language_text(p)} · {p.khz:g} kHz"))
        row.add_suffix(Gtk.Label(label=when, css_classes=["lw-label-dim"]))
        return row
