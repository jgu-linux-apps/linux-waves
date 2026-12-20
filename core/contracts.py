"""Backend contracts (abstract, async) between the UI/app and the feature modules.

Only the demo backends in ``modules/*/demo.py`` implement these today. Real backends (an internet PTT
server, a KiwiSDR/WebSDR client, PipeWire audio) will implement the same methods, so the UI and the
controllers do not change when they arrive. Network-facing methods are ``async``: the app runs them on an
asyncio loop in a worker thread (see ``core.asyncrunner``), never on the GTK main thread."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Sequence

from .models import AudioSettings, Channel, ReceiverInfo, SpectrumFrame, Station, User


class BackendError(Exception):
    """Raised by a backend for a failure the UI should show (no connection, refused, ...)."""


class PTTBackend(ABC):
    """Voice channels: who is there, joining, and keying the transmitter."""

    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def disconnect(self) -> None: ...

    @abstractmethod
    async def list_channels(self) -> Sequence[Channel]: ...

    @abstractmethod
    async def join(self, channel_id: str) -> Sequence[User]: ...

    @abstractmethod
    async def start_transmit(self) -> None:
        """Key the transmitter. Must be cheap: called on the PTT press."""

    @abstractmethod
    async def stop_transmit(self) -> None:
        """Unkey. Must never raise for 'not transmitting': release is always safe."""

    @abstractmethod
    async def list_stations(self) -> Sequence[Station]: ...


class SDRBackend(ABC):
    """A remote or local receiver delivering spectrum frames (later also demodulated audio)."""

    @abstractmethod
    async def open(self, station_id: str | None = None) -> None: ...

    @abstractmethod
    async def close(self) -> None: ...

    @abstractmethod
    async def tune(self, frequency_hz: float, mode: str) -> None: ...

    @abstractmethod
    def frames(self) -> AsyncIterator[SpectrumFrame]: ...


class AudioBackend(ABC):
    """Microphone side. v0.0.2: GstMicMonitor (read-only level). No device setting is ever changed."""

    @abstractmethod
    async def start(self) -> None: ...

    @abstractmethod
    async def stop(self) -> None: ...

    @abstractmethod
    async def apply(self, settings: AudioSettings) -> None: ...

    @abstractmethod
    def input_level(self) -> float:
        """Current microphone level 0.0-1.0."""


class ReceiverBackend(ABC):
    """A real remote receiver that streams demodulated audio (v0.0.2: KiwiSDR).

    Connection state is reported through the callback given to the implementation, not returned, because a
    receiver can change state on its own (busy, time limit, network loss)."""

    @abstractmethod
    async def probe(self, address: str) -> ReceiverInfo:
        """Read the receiver's public status for the one address the user entered. Never scans."""

    @abstractmethod
    async def open(self, address: str, frequency_khz: float, mode: str) -> None: ...

    @abstractmethod
    async def tune(self, frequency_khz: float, mode: str) -> None: ...

    @abstractmethod
    async def close(self) -> None:
        """Disconnect and stop audio. Safe to call at any time, also twice."""


class AudioSink(ABC):
    """Playback of a PCM stream. Called from the backend's thread; implementations must be thread-safe."""

    @abstractmethod
    def start(self, rate: int, fmt: str = "S16BE") -> None: ...

    @abstractmethod
    def write(self, pcm: bytes) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...

    @abstractmethod
    def set_volume(self, volume: float) -> None:
        """0.0-1.0, the app's own playback volume (the system mixer is not touched)."""
