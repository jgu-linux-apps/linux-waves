"""PTTBackend implementation that serves the demonstration data. Nothing leaves the computer."""
from __future__ import annotations

import asyncio
from collections.abc import Sequence

from core.contracts import BackendError, PTTBackend
from core.models import Channel, Station, User

from . import demo_data


class DemoPTTBackend(PTTBackend):
    def __init__(self, latency: float = 0.05) -> None:
        self._latency = latency
        self.connected = False
        self.transmitting = False
        self.channel_id: str | None = None

    async def connect(self) -> None:
        await asyncio.sleep(self._latency)
        self.connected = True

    async def disconnect(self) -> None:
        self.transmitting = False
        self.connected = False

    async def list_channels(self) -> Sequence[Channel]:
        await asyncio.sleep(self._latency)
        return demo_data.CHANNELS

    async def join(self, channel_id: str) -> Sequence[User]:
        if not any(c.id == channel_id for c in demo_data.CHANNELS):
            raise BackendError(f"Unknown channel {channel_id}")
        self.channel_id = channel_id
        return demo_data.USERS

    async def start_transmit(self) -> None:
        self.transmitting = True       # demo: no audio is captured or sent

    async def stop_transmit(self) -> None:
        self.transmitting = False

    async def list_stations(self) -> Sequence[Station]:
        return demo_data.STATIONS
