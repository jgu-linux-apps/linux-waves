"""Preferences and About."""
from __future__ import annotations

from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.paths import AppPaths  # noqa: E402
from core.version import APP_NAME, VERSION  # noqa: E402

from .theme import THEME_LABELS  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

LANGUAGE_LABELS = {"system": N_("System language"), "pl": "Polski", "en": "English"}


class PreferencesDialog(Adw.PreferencesDialog):
    def __init__(self, ctx: "AppContext") -> None:
        super().__init__(title=_("Settings"))
        self.ctx = ctx
        page = Adw.PreferencesPage(title=_("General"), icon_name="emblem-system-symbolic")
        look = Adw.PreferencesGroup(title=_("Appearance"),
                                    description=_("The Aurora theme is independent of the GNOME theme."))
        self._keys = list(THEME_LABELS)
        self.theme_row = Adw.ComboRow(title=_("Theme"),
                                      model=Gtk.StringList.new([_(THEME_LABELS[k]) for k in self._keys]))
        self.theme_row.set_selected(self._keys.index(ctx.settings.theme)
                                    if ctx.settings.theme in self._keys else 0)
        self.theme_row.connect("notify::selected", self._theme_changed)
        look.add(self.theme_row)
        self._langs = list(LANGUAGE_LABELS)
        self.lang_row = Adw.ComboRow(title=_("Language"), subtitle=_("Applied after restarting Linux Waves"),
                                     model=Gtk.StringList.new([_(LANGUAGE_LABELS[k]) for k in self._langs]))
        self.lang_row.set_selected(self._langs.index(ctx.settings.language)
                                   if ctx.settings.language in self._langs else 0)
        self.lang_row.connect("notify::selected", self._lang_changed)
        look.add(self.lang_row)
        page.add(look)

        net = Adw.PreferencesGroup(title=_("Map"))
        self.map_row = Adw.SwitchRow(title=_("Live data on the map"), active=ctx.settings.map_live_data,
                                     subtitle=_("Real voice servers (people online) and public web receivers (KiwiSDR, OpenWebRX, WebSDR). "
                                                "At start-up Linux Waves pings the voice servers on its list and "
                                                "downloads the receiver list. Off: demo stations, no network. "
                                                "Applied after restarting."))
        self.map_row.connect("notify::active", self._map_changed)
        net.add(self.map_row)
        page.add(net)

        paths = AppPaths.default()
        data = Adw.PreferencesGroup(title=_("Data"),
                                    description=_("Linux Waves stores files only in these folders. No account, "
                                                  "no telemetry."))
        for title, path in ((_("Settings"), paths.config_dir), (_("Favorites, saved receivers and voice servers"), paths.data_dir),
                            (_("Logs"), paths.cache_dir)):
            data.add(Adw.ActionRow(title=title, subtitle=str(path), subtitle_selectable=True))
        page.add(data)

        about = Adw.PreferencesGroup(title=_("What is real in this version"))
        about.add(Adw.ActionRow(title=_("WORLD SDR (KiwiSDR, OpenWebRX)"),
                                subtitle=_("Real audio from the receiver you choose: from the public list "
                                           "(downloaded only when you open it) or by typing its address. "
                                           "No receiver is scanned or contacted automatically.")))
        about.add(Adw.ActionRow(title=_("WORLD PTT (Mumble)"),
                                subtitle=_("Real conversations on the voice server you choose, over the internet. "
                                           "The microphone is open only while you hold TALK.")))
        about.add(Adw.ActionRow(title=_("Demonstration"),
                                subtitle=_("Channels before you connect, map stations and links, and the "
                                           "spectrum/waterfall are still demo data. Nothing is ever transmitted "
                                           "over radio.")))
        page.add(about)
        self.add(page)

    def _theme_changed(self, row: Adw.ComboRow, _p: object) -> None:
        idx = row.get_selected()
        if 0 <= idx < len(self._keys):
            self.ctx.set_theme(self._keys[idx])

    def _map_changed(self, row: Adw.SwitchRow, _p: object) -> None:
        self.ctx.settings.map_live_data = row.get_active()
        self.ctx.save_settings()
        self.add_toast(Adw.Toast(title=_("Restart Linux Waves to change the map")))

    def _lang_changed(self, row: Adw.ComboRow, _p: object) -> None:
        idx = row.get_selected()
        if 0 <= idx < len(self._langs):
            self.ctx.settings.language = self._langs[idx]
            self.ctx.save_settings()
            self.add_toast(Adw.Toast(title=_("Restart Linux Waves to change the language")))


def show_about(parent: Gtk.Widget | None) -> None:
    about = Adw.AboutDialog(
        application_name=APP_NAME, application_icon="linux-waves",
        version=VERSION, developer_name="JGu",
        comments=_("Global radio communication and SDR platform for Ubuntu.") + "\n" +
        _("WORLD PTT talks with real people on a Mumble voice server you choose; WORLD SDR plays real audio "
          "from a KiwiSDR or OpenWebRX receiver you choose. Nothing is ever transmitted over radio.") + "\n\n" +
        _("Keyboard: hold Space to talk • Ctrl+, Settings • F1 Help • Ctrl+Q Quit") + "\n" +
        _("Map: drag to pan, scroll or +/− to zoom, click a station for details."),
        website="https://github.com/jgu-linux-apps/linux-waves",
        license_type=Gtk.License.CUSTOM,
        license=_("Freeware. Created by: JGu. Supported by Claude."),
    )
    about.add_legal_section(_("World map"), "Natural Earth, world-atlas", Gtk.License.CUSTOM,
                            _("Natural Earth data is in the public domain. world-atlas: ISC licence, "
                              "Copyright 2013-2019 Michael Bostock."))
    about.add_legal_section("Mumble", None, Gtk.License.CUSTOM,
                            _("Linux Waves speaks the open Mumble protocol. Voice servers are run by their owners, "
                              "each with its own rules. Linux Waves is not affiliated with the Mumble project. "
                              "Opus codec: libopus (BSD licence)."))
    about.add_legal_section("KiwiSDR", None, Gtk.License.CUSTOM,
                            _("KiwiSDR receivers are run by their owners. Respect each receiver's time limits "
                              "and user limits. Linux Waves is not affiliated with KiwiSDR."))
    about.add_legal_section("OpenWebRX", None, Gtk.License.CUSTOM,
                            _("OpenWebRX receivers are run by their owners; one tuner is shared by all listeners. "
                              "Receiver list: receiverbook.de. Linux Waves is not affiliated with OpenWebRX or "
                              "receiverbook.de."))
    about.present(parent)
