"""Is there a free place on an OpenWebRX receiver? (v0.0.12)

Neither the public list nor the receiver's status.json tells how many people listen. The receiver itself does: a full
one answers a new listener with ``backoff``, one with room tells how many listen and which bands it has. So this joins like any listener, reads
the first answer and leaves at once. It never touches the tuner and starts no sound."""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from dataclasses import dataclass

from core.models import ReceiverInfo

from .openwebrx import OPEN_TIMEOUT_S, Connector, StatusFetcher, _default_connect, probe_status, ws_url

log = logging.getLogger(__name__)
FREE, FULL, SILENT, NONE = "free", "full", "silent", "none"
ANSWER_S = 6.0


@dataclass(frozen=True)
class Seat:
    state: str                          # FREE, FULL, SILENT (no usable answer), NONE (no band for any of the services)
    info: ReceiverInfo | None = None    # its bands, when it told them


async def ask(address: str, wanted: tuple[tuple[float, float], ...], fetch: StatusFetcher | None = None,
              connect: Connector | None = None) -> Seat:
    """``wanted``: frequency ranges somebody wants to hear; a receiver without a band in them is not joined."""
    try:
        info = await probe_status(address, fetch)
    except Exception as exc:
        log.info("%s: %s", address, exc)
        return Seat(SILENT)
    if not any(b.start_hz < hi and b.stop_hz > lo for b in info.bands for lo, hi in wanted):
        return Seat(NONE, info)
    ws = None
    try:
        ws = await asyncio.wait_for((connect or _default_connect)(ws_url(address)), OPEN_TIMEOUT_S + 1)
        await ws.send("SERVER DE CLIENT client=linuxwaves type=receiver")
        return Seat(await asyncio.wait_for(_first_answer(ws), ANSWER_S), info)
    except Exception as exc:
        log.info("%s: %s", address, exc)
        return Seat(SILENT, info)
    finally:
        if ws is not None:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(ws.close(), 3)


async def _first_answer(ws) -> str:
    async for message in ws:
        if not isinstance(message, str) or not message.startswith("{"):
            continue
        kind = json.loads(message).get("type")
        if kind == "backoff":
            return FULL
        if kind in ("clients", "profiles"):          # not receiver_details: a full receiver sends that too, before "backoff"
            return FREE
    return SILENT
