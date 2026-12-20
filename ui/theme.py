"""Aurora Dark / Aurora Light, switched live and independent of the GNOME theme.

"system" is an extra choice that follows GNOME's color-scheme (preferred over gtk-theme by libadwaita
itself). The palette file and the layout rules are loaded into one CSS provider so a switch is a single
reload; custom-drawn widgets get the new ``Palette`` through ``Topic.THEME_CHANGED``."""
from __future__ import annotations

import logging

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

from core.events import EventBus, Topic  # noqa: E402
from core.i18n import N_  # noqa: E402

from .palette import Palette  # noqa: E402
from .resources import STYLES  # noqa: E402

log = logging.getLogger(__name__)

THEME_LABELS = {"dark": N_("Aurora Dark"), "light": N_("Aurora Light"), "system": N_("Follow system (Aurora)")}


class ThemeManager:
    def __init__(self, bus: EventBus) -> None:
        self._bus = bus
        self._choice = "dark"
        self._provider = Gtk.CssProvider()
        self._installed = False
        self._base_css = (STYLES / "aurora-base.css").read_text(encoding="utf-8")
        self._palettes = {n: Palette.load(n, STYLES) for n in ("dark", "light")}
        self.palette = self._palettes["dark"]
        self._sm = Adw.StyleManager.get_default()
        self._sm.connect("notify::dark", self._on_system_dark)

    @property
    def choice(self) -> str:
        return self._choice

    def palette_for(self, name: str) -> Palette:
        return self._palettes[name]

    def _install(self) -> None:
        if not self._installed:
            display = Gdk.Display.get_default()
            if display is None:
                raise RuntimeError("No display")
            Gtk.StyleContext.add_provider_for_display(display, self._provider,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 10)
            self._installed = True

    def resolve(self, choice: str) -> str:
        if choice == "system":
            return "dark" if self._system_prefers_dark() else "light"
        return choice if choice in ("dark", "light") else "dark"

    def _system_prefers_dark(self) -> bool:
        # valid while the colour scheme is DEFAULT, which apply("system") sets before resolving
        return bool(self._sm.get_dark())

    def apply(self, choice: str) -> str:
        self._install()
        self._choice = choice if choice in THEME_LABELS else "dark"
        if self._choice == "system":
            self._sm.set_color_scheme(Adw.ColorScheme.DEFAULT)
        effective = self.resolve(self._choice)
        if self._choice != "system":
            self._sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK if effective == "dark"
                                      else Adw.ColorScheme.FORCE_LIGHT)
        css = (STYLES / f"aurora-{effective}.css").read_text(encoding="utf-8") + "\n" + self._base_css
        self._provider.load_from_string(css)
        self.palette = self._palettes[effective]
        log.info("Theme %s (%s)", self._choice, effective)
        self._bus.publish(Topic.THEME_CHANGED, effective)
        return effective

    def _on_system_dark(self, *_args: object) -> None:
        if self._choice == "system" and self.palette.name != self.resolve("system"):
            self.apply("system")
