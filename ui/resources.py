"""Locations of bundled resources (works from the source tree and from /usr/share/linux-waves)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESOURCES = ROOT / "resources"
STYLES = RESOURCES / "styles"
ICONS = RESOURCES / "icons"
MAPS = RESOURCES / "maps"
