"""S-meter scale used by the UI. The synthetic band puts S9 at -60 dB (relative, not dBm)."""
from __future__ import annotations


def s_meter(db: float) -> tuple[float, str]:
    """Return (position 0..1 on the meter, label such as 'S7' or 'S9+20')."""
    if db <= -60:
        level = .56 * max(0.0, (db + 100) / 40)
        return level, f"S{max(1, min(9, 1 + round((db + 100) / 5)))}"
    over = min(40.0, db + 60)
    return min(1.0, .56 + .40 * over / 40), "S9+" if over < 5 else f"S9+{int(round(over / 10) * 10)}"


def s_meter_dbm(dbm: float) -> tuple[float, str]:
    """Real receiver signal (HF convention: S9 = -73 dBm, 6 dB per S unit) -> (position 0..1, label)."""
    if dbm <= -73:
        s = max(0.0, (dbm + 127) / 6)              # S0 at -127 dBm
        return .56 * min(1.0, max(0.0, (s - 1) / 8)), f"S{max(1, min(9, round(s)))}"
    over = min(40.0, dbm + 73)
    return min(1.0, .56 + .40 * over / 40), "S9+" if over < 5 else f"S9+{int(round(over / 10) * 10)}"
