"""Per-user locations (XDG). Linux Waves never writes outside these three directories."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .version import APP_SLUG


def _xdg(var: str, fallback: str) -> Path:
    value = os.environ.get(var, "").strip()
    return Path(value) if value and os.path.isabs(value) else Path.home() / fallback


@dataclass(frozen=True)
class AppPaths:
    config_dir: Path   # ~/.config/linux-waves      settings.json
    data_dir: Path     # ~/.local/share/linux-waves future favourites, channel cache
    cache_dir: Path    # ~/.cache/linux-waves        logs

    @classmethod
    def default(cls) -> "AppPaths":
        return cls(config_dir=_xdg("XDG_CONFIG_HOME", ".config") / APP_SLUG,
                   data_dir=_xdg("XDG_DATA_HOME", ".local/share") / APP_SLUG,
                   cache_dir=_xdg("XDG_CACHE_HOME", ".cache") / APP_SLUG)

    @property
    def settings_file(self) -> Path:
        return self.config_dir / "settings.json"

    @property
    def directory_cache(self) -> Path:
        return self.cache_dir / "kiwisdr-directory.json"

    @property
    def userdata_file(self) -> Path:
        return self.data_dir / "userdata.json"

    @property
    def log_file(self) -> Path:
        return self.cache_dir / f"{APP_SLUG}.log"

    def ensure(self) -> None:
        for d in (self.config_dir, self.data_dir, self.cache_dir):
            d.mkdir(parents=True, exist_ok=True, mode=0o700)
