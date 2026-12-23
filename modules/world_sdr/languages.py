"""Which broadcasts somebody is likely to understand: the languages of their system, then those of the place they chose."""
from __future__ import annotations

from .airfields import airfields_near

# two-letter code of a system language -> ISO 639-3 as in the broadcast schedule
ISO3 = {"ar": "arb", "bg": "bul", "bn": "ben", "cs": "ces", "da": "dan", "de": "deu", "el": "ell", "en": "eng", "es": "spa",
        "fa": "fas", "fi": "fin", "fr": "fra", "hi": "hin", "hr": "hrv", "hu": "hun", "id": "ind", "it": "ita", "ja": "jpn",
        "ko": "kor", "nb": "nor", "nl": "nld", "no": "nor", "pl": "pol", "pt": "por", "ro": "ron", "ru": "rus", "sk": "slk",
        "sr": "srp", "sv": "swe", "sw": "swh", "ta": "tam", "th": "tha", "tr": "tur", "uk": "ukr", "ur": "urd", "vi": "vie",
        "zh": "zho"}
SPOKEN = {"PL": "pl", "UA": "uk", "DE": "de", "AT": "de", "CH": "de", "FR": "fr", "BE": "nl", "NL": "nl", "ES": "es", "PT": "pt",
          "BR": "pt", "IT": "it", "GR": "el", "TR": "tr", "RO": "ro", "MD": "ro", "HU": "hu", "CZ": "cs", "SK": "sk", "BG": "bg",
          "HR": "hr", "RS": "sr", "RU": "ru", "BY": "ru", "SE": "sv", "NO": "no", "DK": "da", "FI": "fi", "JP": "ja", "KR": "ko",
          "CN": "zh", "TW": "zh", "TH": "th", "VN": "vi", "ID": "id", "IN": "hi", "PK": "ur", "BD": "bn", "IR": "fa", "SA": "ar",
          "EG": "ar", "MA": "ar", "DZ": "ar", "TN": "ar", "IQ": "ar", "SY": "ar", "AE": "ar", "MX": "es", "AR": "es", "CL": "es",
          "CO": "es", "PE": "es", "VE": "es", "CU": "es", "EC": "es", "UY": "es", "KE": "sw", "TZ": "sw", "AO": "pt", "MZ": "pt",
          "SN": "fr", "CI": "fr", "CD": "fr", "CM": "fr"}


def country_at(lat: float, lon: float) -> str:
    """Country of the nearest airfield, '' far from any."""
    near = airfields_near(lat, lon, 1, 300.0)
    return near[0][1].country if near else ""


def understood(system: list[str], where: tuple[float, float]) -> tuple[str, ...]:
    """ISO 639-3 codes, the best first. ``system``: names like 'pl_PL.UTF-8', 'pl', 'C'."""
    names = [s[:2].lower() for s in system if s[2:3] in ("", "_", ".", "-", "@")]
    names += ["en", SPOKEN.get(country_at(*where), "")]
    return tuple(dict.fromkeys(ISO3[n] for n in names if n in ISO3))
