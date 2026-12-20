"""Feature modules. Each one depends on ``core`` only, never on a sibling module."""
from __future__ import annotations

from dataclasses import dataclass

from core.i18n import N_


@dataclass(frozen=True)
class ModuleInfo:
    id: str
    title: str
    icon: str
    hint: str = ""       # tab tooltip: what you can do there (English msgid, translated by the UI)


NAVIGATION: tuple[ModuleInfo, ...] = (
    ModuleInfo("world_ptt", "WORLD PTT", "lw-ptt-symbolic",
               N_("Talk: connect to a voice server and talk with people around the world in its channels. "
                  "Hold the TALK key or Space to speak – over the internet, not over a radio.")),
    ModuleInfo("world_sdr", "WORLD SDR", "lw-sdr-symbolic",
               N_("Listen: connect to a real KiwiSDR receiver somewhere in the world, pick a frequency "
                  "and hear the radio live. Use the magnifier to find a receiver.")),
    ModuleInfo("world_map", "WORLD MAP", "lw-globe-symbolic",
               N_("See: the world map of stations and public receivers. The tower button shows real "
                  "KiwiSDR receivers; click one to connect and listen.")),
    ModuleInfo("audio_control", "AUDIO CONTROL", "lw-sliders-symbolic",
               N_("Sound: Linux Waves' playback volume and a live microphone level meter. System audio "
                  "settings are never changed.")),
)
