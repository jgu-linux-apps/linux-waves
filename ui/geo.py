"""Map maths without GTK: equirectangular projection with zoom/pan, great-circle arcs, hit testing."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

LAT_TOP, LAT_BOTTOM = 82.0, -58.0          # Antarctica and the far north are cropped like on wall maps
LAT_SPAN = LAT_TOP - LAT_BOTTOM


def load_rings(path: Path) -> list[list[float]]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    rings = data.get("rings", [])
    if not isinstance(rings, list):
        raise ValueError("map file has no rings")
    return [part for flat in rings for part in unwrap_ring(flat)]


def unwrap_ring(flat: list[float]) -> list[list[float]]:
    """A ring that crosses the antimeridian (Russia, Fiji…) jumps from +180 to -180 between two points; drawn as
    is, that edge runs across the whole map. Make its longitudes continuous instead and add a copy shifted by
    360°, so both halves are drawn where they belong."""
    lons = flat[0::2]
    if not any(abs(b - a) > 180 for a, b in zip(lons, lons[1:])):
        return [flat]
    out = [flat[0], flat[1]]
    shift = 0.0
    for i in range(2, len(flat), 2):
        step = flat[i] - flat[i - 2]
        if step > 180:
            shift -= 360
        elif step < -180:
            shift += 360
        out += [flat[i] + shift, flat[i + 1]]
    lo, hi = min(out[0::2]), max(out[0::2])
    parts = [out]
    for off in (-360.0, 360.0):
        if (lo + off) < 180 and (hi + off) > -180:
            parts.append([v + off if j % 2 == 0 else v for j, v in enumerate(out)])
    return parts


@dataclass
class Viewport:
    width: float = 800
    height: float = 400
    zoom: float = 1.0
    center_lon: float = 10.0
    center_lat: float = 12.0
    min_zoom: float = 1.0
    max_zoom: float = 90.0

    @property
    def scale(self) -> float:
        """Pixels per degree. At zoom 1 the cropped world covers the whole widget."""
        return max(self.width / 360.0, self.height / LAT_SPAN) * self.zoom

    @property
    def scale_y(self) -> float:
        """Pixels per degree of latitude. The whole world stays a plain grid; zoomed in, a degree of latitude is
        longer than one of longitude, as on the ground, so that countries keep their shape."""
        t = max(0.0, min(1.0, (self.zoom - 2.0) / 4.0))
        return self.scale * (1 + t * (1 / math.cos(math.radians(min(72.0, abs(self.center_lat)))) - 1))

    def show(self, lat: float, lon: float, degrees_lon: float) -> None:
        """Centre on a place with ``degrees_lon`` of longitude across the widget."""
        self.center_lat, self.center_lon = lat, lon
        self.zoom *= (self.width / degrees_lon) / self.scale
        self.clamp()

    def clamp(self) -> None:
        self.zoom = max(self.min_zoom, min(self.max_zoom, self.zoom))
        half_w = self.width / 2 / self.scale
        half_h = self.height / 2 / self.scale_y
        lo, hi = -180 + half_w, 180 - half_w
        self.center_lon = 0.0 if lo > hi else max(lo, min(hi, self.center_lon))
        lo, hi = LAT_BOTTOM + half_h, LAT_TOP - half_h
        self.center_lat = (LAT_TOP + LAT_BOTTOM) / 2 if lo > hi else max(lo, min(hi, self.center_lat))

    def to_screen(self, lon: float, lat: float) -> tuple[float, float]:
        s = self.scale
        return (self.width / 2 + (lon - self.center_lon) * s, self.height / 2 - (lat - self.center_lat) * self.scale_y)

    def to_geo(self, x: float, y: float) -> tuple[float, float]:
        s = self.scale
        return (self.center_lon + (x - self.width / 2) / s, self.center_lat - (y - self.height / 2) / self.scale_y)

    def pan_pixels(self, dx: float, dy: float) -> None:
        s = self.scale
        self.center_lon -= dx / s
        self.center_lat += dy / self.scale_y
        self.clamp()

    def zoom_at(self, factor: float, x: float, y: float) -> None:
        """Zoom keeping the geographic point under (x, y) fixed."""
        lon, lat = self.to_geo(x, y)
        self.zoom *= factor
        self.clamp()
        nx, ny = self.to_screen(lon, lat)
        self.pan_pixels(x - nx, y - ny)

    def reset(self) -> None:
        self.zoom, self.center_lon, self.center_lat = 1.0, 10.0, 12.0
        self.clamp()


def great_circle(lat1: float, lon1: float, lat2: float, lon2: float, steps: int = 48) -> list[tuple[float, float]]:
    """Points (lon, lat) along the great circle, longitudes unwrapped (may exceed ±180)."""
    p1, l1, p2, l2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = (math.cos(p1) * math.cos(l1), math.cos(p1) * math.sin(l1), math.sin(p1))
    b = (math.cos(p2) * math.cos(l2), math.cos(p2) * math.sin(l2), math.sin(p2))
    dot = max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))
    omega = math.acos(dot)
    pts: list[tuple[float, float]] = []
    prev_lon: float | None = None
    for i in range(steps + 1):
        t = i / steps
        if omega < 1e-9:
            v = a
        else:
            k1 = math.sin((1 - t) * omega) / math.sin(omega)
            k2 = math.sin(t * omega) / math.sin(omega)
            v = tuple(k1 * x + k2 * y for x, y in zip(a, b))
        lat = math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
        lon = math.degrees(math.atan2(v[1], v[0]))
        if prev_lon is not None:
            while lon - prev_lon > 180:
                lon -= 360
            while lon - prev_lon < -180:
                lon += 360
        prev_lon = lon
        pts.append((lon, lat))
    return pts


def nearest(points: list[tuple[str, float, float]], x: float, y: float, radius: float) -> str | None:
    """Id of the closest screen point within ``radius`` pixels."""
    best, best_d = None, radius * radius
    for pid, px, py in points:
        d = (px - x) ** 2 + (py - y) ** 2
        if d <= best_d:
            best, best_d = pid, d
    return best


def cluster(points: list[tuple[float, float]], cell_x: float, cell_y: float, merge: float = 0.8) -> list[list[int]]:
    """Groups of indices of (lon, lat) points that would be drawn on top of each other. A cell is that many degrees
    wide and high; cells are fixed to the map, so groups do not reshuffle while panning."""
    cells: dict[tuple[int, int], list[int]] = {}
    for i, (lon, lat) in enumerate(points):
        cells.setdefault((math.floor(lon / cell_x), math.floor(lat / cell_y)), []).append(i)

    def middle(idx: list[int]) -> tuple[float, float]:
        return (sum(points[i][0] for i in idx) / len(idx), sum(points[i][1] for i in idx) / len(idx))
    out: list[tuple[list[int], float, float]] = []
    index: dict[tuple[int, int], list[int]] = {}                 # which groups have their middle in a cell

    def cell(x: float, y: float) -> tuple[int, int]:
        return math.floor(x / cell_x), math.floor(y / cell_y)
    for idx in sorted(cells.values(), key=len, reverse=True):     # neighbours split by a cell border join up
        x, y = middle(idx)
        cx, cy = cell(x, y)
        around = (k for i in (-1, 0, 1) for j in (-1, 0, 1) for k in index.get((cx + i, cy + j), ()))
        near = next((k for k in around if math.hypot((x - out[k][1]) / cell_x, (y - out[k][2]) / cell_y) < merge), None)
        if near is None:
            index.setdefault((cx, cy), []).append(len(out))
            out.append((idx, x, y))
            continue
        group, gx, gy = out[near]
        out[near] = (group + idx, *middle(group + idx))
        old, new = cell(gx, gy), cell(*out[near][1:])
        if new != old:
            index[old].remove(near)
            index.setdefault(new, []).append(near)
    return [g for g, _x, _y in out]
