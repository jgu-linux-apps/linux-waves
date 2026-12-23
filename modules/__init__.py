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
    ModuleInfo("world_sdr", N_("Listen"), "lw-sdr-symbolic",
               N_("Railway, ports, airports and more near you, live from public radio receivers.")),
    ModuleInfo("world_ptt", N_("Talk"), "lw-ptt-symbolic",
               N_("Join a voice server and talk with people over the internet, like with a walkie-talkie. "
                  "Hold the TALK key or Space to speak.")),
    ModuleInfo("world_map", N_("Map"), "lw-globe-symbolic",
               N_("Public receivers and voice servers on a map. Click one to see what it is, then connect.")),
    ModuleInfo("find", N_("Find receivers"), "system-search-symbolic",          # opened from Listen, no tab of its own
               N_("Find: public receivers near you, and which of them really have airports, ports, railway "
                  "and more.")),
)
