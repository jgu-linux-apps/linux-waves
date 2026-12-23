"""Is there a newer Linux Waves on GitHub? (v0.0.12)

One request to the public GitHub API for the latest release; only its version number is used. Nothing is downloaded or
installed: the app shows the number and opens the release page in the browser on a click."""
from __future__ import annotations

import asyncio
import json
import re
import urllib.request
from typing import Callable

from core.version import VERSION

API_URL = "https://api.github.com/repos/jgu-linux-apps/linux-waves/releases/latest"
PAGE_URL = "https://github.com/jgu-linux-apps/linux-waves/releases/latest"
ASK_AGAIN_S = 24 * 3600
TIMEOUT_S = 15.0
MAX_BYTES = 1024 * 1024
_NUMBER = re.compile(r"v?(\d{1,6}(?:\.\d{1,6}){1,3})")


def number(tag: object) -> str:
    """"v0.0.12" -> "0.0.12"; "" for anything that is not a plain release number."""
    m = _NUMBER.fullmatch(str(tag or "").strip())
    return m.group(1) if m else ""


def is_newer(version: str, than: str = VERSION) -> bool:
    a, b = ([int(x) for x in v.split(".")] if (v := number(s)) else [] for s in (version, than))
    if not a or not b:
        return False
    size = max(len(a), len(b))
    return a + [0] * (size - len(a)) > b + [0] * (size - len(b))


def _fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"LinuxWaves/{VERSION}",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:       # noqa: S310 - fixed https URL
        return resp.read(MAX_BYTES)


async def latest(fetch: Callable[[str], bytes] = _fetch) -> str:
    """Number of the latest release. Raises OSError or ValueError when there is no usable answer."""
    data = json.loads(await asyncio.to_thread(fetch, API_URL))
    found = number(data.get("tag_name")) if isinstance(data, dict) else ""
    if not found:
        raise ValueError("no release number in the answer")
    return found
