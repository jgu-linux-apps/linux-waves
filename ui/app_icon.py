"""Light/dark application icon that follows GNOME's colour scheme while Linux Waves is running.

No helper process: the switch happens inside the app, in reaction to GSettings change signals, and stops
when the app quits. Two places are updated:
  * the in-app window icon (Gtk default icon name -> linux-waves-dark / linux-waves-light);
  * the launcher/dock icon, through a per-user override file
    ~/.local/share/icons/hicolor/scalable/apps/linux-waves.svg (written only when the variant changes,
    and only if that file does not exist or was written by Linux Waves). While the app is closed the
    last used variant stays.
The system preference is read from org.gnome.desktop.interface color-scheme; gtk-theme is used only as
a fallback when color-scheme is 'default'."""
from __future__ import annotations

import logging
import os
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, Gtk  # noqa: E402

from .resources import ICONS  # noqa: E402

log = logging.getLogger(__name__)

SCHEMA = "org.gnome.desktop.interface"
MARKER = "<!-- linux-waves icon variant:"


def prefers_dark(color_scheme: str, gtk_theme: str) -> bool:
    """color-scheme wins; gtk-theme (e.g. 'Yaru-blue-dark') only decides when color-scheme is 'default'."""
    if color_scheme == "prefer-dark":
        return True
    if color_scheme == "prefer-light":
        return False
    return gtk_theme.lower().endswith("-dark") or gtk_theme.lower().endswith(":dark")


def variant_svg(variant: str, source_dir: Path | None = None) -> str:
    src = (source_dir or ICONS / "hicolor" / "scalable" / "apps") / f"linux-waves-{variant}.svg"
    text = src.read_text(encoding="utf-8")
    return text.rstrip() + f"\n{MARKER} {variant} -->\n"


def user_icon_path() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "icons" / "hicolor" / "scalable" / "apps" / "linux-waves.svg"


def write_override(variant: str, target: Path, source_dir: Path | None = None) -> bool:
    """Write the variant to target. Returns True when the file changed. Never touches a foreign file."""
    content = variant_svg(variant, source_dir)
    if target.exists():
        current = target.read_text(encoding="utf-8", errors="replace")
        if MARKER not in current:
            log.info("leaving %s alone: not written by Linux Waves", target)
            return False
        if current == content:
            return False
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".svg.tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(target)
    try:      # bump the theme dir mtime so GNOME Shell notices the new icon
        os.utime(target.parents[2])
    except OSError:
        pass
    return True


class IconSwitcher:
    def __init__(self, override: Path | None = None, write_dock_icon: bool = True) -> None:
        self.override = override or user_icon_path()
        self.write_dock_icon = write_dock_icon
        self.variant = ""
        self._settings: Gio.Settings | None = None
        src = Gio.SettingsSchemaSource.get_default()
        if src is not None and src.lookup(SCHEMA, True) is not None:
            self._settings = Gio.Settings.new(SCHEMA)
            self._settings.connect("changed::color-scheme", self._changed)
            self._settings.connect("changed::gtk-theme", self._changed)
        self.update()

    def system_dark(self) -> bool:
        if self._settings is None:
            return True                      # no GNOME settings: the default icon is the dark tile
        return prefers_dark(self._settings.get_string("color-scheme"), self._settings.get_string("gtk-theme"))

    def update(self) -> str:
        variant = "dark" if self.system_dark() else "light"
        if variant != self.variant:
            self.variant = variant
            Gtk.Window.set_default_icon_name(f"linux-waves-{variant}")
            if self.write_dock_icon:
                try:
                    write_override(variant, self.override)
                except OSError as exc:
                    log.warning("cannot update the launcher icon: %s", exc)
        return variant

    def _changed(self, *_a: object) -> None:
        self.update()

    def close(self) -> None:
        if self._settings is not None:
            self._settings = None            # drop signal handlers with the object
