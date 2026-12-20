"""Palette parsing shared by CSS and Cairo. GTK-free so it can be unit tested."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_DEFINE = re.compile(r"@define-color\s+(lw_[a-z0-9_]+)\s+#([0-9a-fA-F]{6})\s*;")

RGB = tuple[float, float, float]


def parse_palette(css: str) -> dict[str, RGB]:
    out: dict[str, RGB] = {}
    for name, hexv in _DEFINE.findall(css):
        out[name[3:]] = (int(hexv[0:2], 16) / 255, int(hexv[2:4], 16) / 255, int(hexv[4:6], 16) / 255)
    return out


@dataclass(frozen=True)
class Palette:
    name: str           # "dark" | "light"
    colors: dict[str, RGB]

    def __getitem__(self, key: str) -> RGB:
        return self.colors[key]

    def rgba(self, key: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
        r, g, b = self.colors[key]
        return r, g, b, alpha

    @property
    def dark(self) -> bool:
        return self.name == "dark"

    @classmethod
    def load(cls, name: str, styles_dir: Path) -> "Palette":
        return cls(name, parse_palette((styles_dir / f"aurora-{name}.css").read_text(encoding="utf-8")))


def lerp(a: RGB, b: RGB, t: float) -> RGB:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t


def colormap(stops: list[RGB], n: int = 256) -> list[RGB]:
    """Piecewise-linear colour ramp through ``stops``."""
    out = []
    seg = len(stops) - 1
    for i in range(n):
        x = i / (n - 1) * seg
        k = min(int(x), seg - 1)
        out.append(lerp(stops[k], stops[k + 1], x - k))
    return out


def relative_luminance(c: RGB) -> float:
    def ch(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def contrast(a: RGB, b: RGB) -> float:
    la, lb = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
