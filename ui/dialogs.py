"""Preferences and About."""
from __future__ import annotations

from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from modules import updates  # noqa: E402
from core.events import Topic  # noqa: E402
from core.i18n import N_, _  # noqa: E402
from core.paths import AppPaths  # noqa: E402
from core.version import APP_NAME, VERSION  # noqa: E402

from modules.world_sdr.listen import search_places  # noqa: E402
from modules.world_sdr.usb import explain  # noqa: E402

from .theme import THEME_LABELS  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

# tuner R820T/R828D (RTL-SDR Blog V3 and V4, Nooelec), tenths of dB; the real steps are read when the receiver is used
USUAL_GAINS = (0, 9, 14, 27, 37, 77, 87, 125, 144, 157, 166, 197, 207, 229, 254, 280, 297, 328, 338, 364, 372, 386, 402, 421,
               434, 439, 445, 480, 496)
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

        page.add(self._antenna_group())

        demo = Adw.PreferencesGroup(title=_("Demonstration content"))
        self.demo_row = Adw.SwitchRow(title=_("Show made-up channels and spectrum"), active=ctx.settings.demo_content,
                                      subtitle=_("The demo panel of the first versions: invented channels and people, "
                                                 "labelled DEMO. Nothing in it is real. Applied after restarting."))
        self.demo_row.connect("notify::active", self._demo_changed)
        demo.add(self.demo_row)
        page.add(demo)

        news = Adw.PreferencesGroup(title=_("Updates"))
        self.update_row = Adw.SwitchRow(title=_("Tell me about new versions"), active=ctx.settings.update_check,
                                        subtitle=_("Asks GitHub once a day for the number of the latest release. Nothing is "
                                                   "downloaded or installed by itself."))
        self.update_row.connect("notify::active", self._update_changed)
        news.add(self.update_row)
        self.check_row = Adw.ActionRow(title=_("Installed version: {number}").format(number=VERSION))
        self.check_btn = Gtk.Button(label=_("Check now"), valign=Gtk.Align.CENTER, sensitive=ctx.runner is not None)
        self.check_btn.connect("clicked", self._check_update)
        self.check_row.add_suffix(self.check_btn)
        news.add(self.check_row)
        page.add(news)

        paths = AppPaths.default()
        data = Adw.PreferencesGroup(title=_("Data"),
                                    description=_("Linux Waves stores files only in these folders. No account, "
                                                  "no telemetry."))
        for title, path in ((_("Settings"), paths.config_dir), (_("Favorites, saved receivers and voice servers"), paths.data_dir),
                            (_("Logs"), paths.cache_dir)):
            data.add(Adw.ActionRow(title=title, subtitle=str(path), subtitle_selectable=True))
        page.add(data)

        about = Adw.PreferencesGroup(title=_("What is real in this version"))
        about.add(Adw.ActionRow(title=_("Listening (KiwiSDR, OpenWebRX)"),
                                subtitle=_("Real audio from the receiver you choose: from the public list "
                                           "(downloaded only when you open it) or by typing its address. "
                                           "While Listen is open, a few nearby receivers are asked whether they have a free place.")))
        about.add(Adw.ActionRow(title=_("My antenna"),
                                subtitle=_("Real sound from your own USB receiver, computed on this computer. Nothing is sent "
                                           "or recorded.")))
        about.add(Adw.ActionRow(title=_("Talking (Mumble, FRN)"),
                                subtitle=_("Real conversations on the voice server you choose, over the internet. "
                                           "The microphone is open only while you hold TALK.")))
        about.add(Adw.ActionRow(title=_("Demonstration"),
                                subtitle=_("Made-up channels, people and a synthetic spectrum appear only when you switch them "
                                           "on under “Demonstration content”, made-up map stations only without live data.")))
        page.add(about)
        self.add(page)

    # ---------------------------------------------------------------- the user's own USB receiver
    def _antenna_group(self) -> Adw.PreferencesGroup:
        ctx, s = self.ctx, self.ctx.settings
        g = Adw.PreferencesGroup(title=_("My antenna (USB receiver)"),
                                 description=_("A small RTL-SDR receiver in a USB port of this computer. It plays railway, "
                                               "ports and airports around you without the internet. It only receives."))
        found = ctx.usb_devices
        if len(found) > 1:
            self.usb_row = Adw.ComboRow(title=_("Receiver"), model=Gtk.StringList.new(
                [f"{i + 1}. {d.title} {d.serial}".strip() for i, d in enumerate(found)]))
            self.usb_row.set_selected(min(s.usb_device, len(found) - 1))
            self.usb_row.connect("notify::selected", lambda r, _p: self._usb_set("usb_device", r.get_selected()))
        else:
            self.usb_row = Adw.ActionRow(title=_("Receiver"), subtitle_lines=4, subtitle=GLib.markup_escape_text(
                explain(ctx.usb_problem) if ctx.usb_problem else found[0].title if found else
                _("None is plugged in. The internet receivers need nothing.")))
        g.add(self.usb_row)
        self.antenna_row = Adw.EntryRow(title=_("Where the antenna stands (city)"), text=s.antenna_place, show_apply_button=True)
        self.antenna_row.connect("apply", self._antenna_place)
        g.add(self.antenna_row)
        steps = getattr(getattr(ctx.receiver, "own", None), "gains", ()) or USUAL_GAINS
        self._gains = [-1, *steps]
        self.gain_row = Adw.ComboRow(title=_("Gain"), subtitle=_("Automatic is right for most antennas. Strong local stations "
                                                                "in every channel: choose a lower one."),
                                     model=Gtk.StringList.new([_("Automatic"), *(f"{v / 10:.1f} dB" for v in steps)]))
        self.gain_row.set_selected(min(range(len(self._gains)), key=lambda i: abs(self._gains[i] - s.usb_gain))
                                   if s.usb_gain >= 0 else 0)
        self.gain_row.connect("notify::selected", lambda r, _p: self._usb_set("usb_gain", self._gains[r.get_selected()]))
        g.add(self.gain_row)
        self.ppm_row = Adw.SpinRow.new_with_range(-200, 200, 1)
        self.ppm_row.set_title(_("Frequency correction (ppm)"))
        self.ppm_row.set_subtitle(_("0 for RTL-SDR Blog and Nooelec. Cheap receivers without a stable clock may need 20 to 80."))
        self.ppm_row.set_value(s.usb_ppm)
        self.ppm_row.connect("notify::value", lambda r, _p: self._usb_set("usb_ppm", int(r.get_value())))
        g.add(self.ppm_row)
        return g

    def _usb_set(self, name: str, value: int) -> None:
        if getattr(self.ctx.settings, name) != value:
            setattr(self.ctx.settings, name, value)
            self.ctx.usb_changed()

    def _antenna_place(self, row: Adw.EntryRow) -> None:
        found = search_places(row.get_text(), 1)
        if found:
            row.remove_css_class("error")
            row.set_title(_("Where the antenna stands (city)"))
            row.set_text(found[0].name)
            self.ctx.set_antenna_place(found[0].name, found[0].lat, found[0].lon)
        else:
            row.add_css_class("error")
            row.set_title(_("not found – try a bigger city nearby or an airport code (GDN)"))

    def _theme_changed(self, row: Adw.ComboRow, _p: object) -> None:
        idx = row.get_selected()
        if 0 <= idx < len(self._keys):
            self.ctx.set_theme(self._keys[idx])

    def _map_changed(self, row: Adw.SwitchRow, _p: object) -> None:
        self.ctx.settings.map_live_data = row.get_active()
        self.ctx.save_settings()
        self.add_toast(Adw.Toast(title=_("Restart Linux Waves to change the map")))

    def _update_changed(self, row: Adw.SwitchRow, _p: object) -> None:
        self.ctx.settings.update_check = row.get_active()
        self.ctx.save_settings()
        self.ctx.bus.publish(Topic.UPDATE, self.ctx.settings.update_version)

    def _check_update(self, btn: Gtk.Button) -> None:
        btn.set_sensitive(False)
        self.check_row.set_subtitle(_("Asking GitHub…"))
        self.ctx.check_update(self._update_answer)

    def _update_answer(self, version: str | None) -> None:
        self.check_btn.set_sensitive(True)
        if version is None:
            text = _("GitHub did not answer. Try again later.")
        elif updates.is_newer(version):
            text = _("Version {number} is out").format(number=version)
            link = Gtk.LinkButton(uri=updates.PAGE_URL, label=_("Download"), valign=Gtk.Align.CENTER)
            self.check_btn.set_visible(False)
            self.check_row.add_suffix(link)
        else:
            text = _("You have the latest version")
        self.check_row.set_subtitle(text)

    def _demo_changed(self, row: Adw.SwitchRow, _p: object) -> None:
        self.ctx.settings.demo_content = row.get_active()
        self.ctx.save_settings()
        self.add_toast(Adw.Toast(title=_("Restart Linux Waves to change the demonstration content")))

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
        _("Listen plays real audio from a public receiver you choose; Talk connects you with real people on a voice "
          "server you choose. Linux Waves never keys a radio itself; servers linked to radio gateways are marked.") + "\n\n" +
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
