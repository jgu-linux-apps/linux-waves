"""Channel list and selection state, independent of GTK."""
from __future__ import annotations

from collections.abc import Sequence

from core.events import EventBus, Topic
from core.models import Channel, ChannelKind, User
from core.userdata import DEFAULT_FAVORITES


class ChannelService:
    def __init__(self, bus: EventBus, favorites: list[str] | None = None) -> None:
        self._bus = bus
        # the list object is shared with UserData, so toggles are saved without copying back
        self._favorites = favorites if favorites is not None else list(DEFAULT_FAVORITES)
        self._channels: list[Channel] = []
        self._users: list[User] = []
        self._current: Channel | None = None

    def set_channels(self, channels: Sequence[Channel]) -> None:
        self._channels = list(channels)

    def set_users(self, users: Sequence[User]) -> None:
        self._users = list(users)

    def all(self) -> list[Channel]:
        return list(self._channels)

    @property
    def users(self) -> list[User]:
        return list(self._users)

    @property
    def current(self) -> Channel | None:
        return self._current

    def by_kind(self, kind: ChannelKind) -> list[Channel]:
        """Channels of a kind that are not favorites (a starred channel moves to the FAVORITES section)."""
        return [c for c in self._channels if c.kind is kind and c.id not in self._favorites]

    def favorites(self) -> list[Channel]:
        by_id = {c.id: c for c in self._channels}
        return [by_id[f] for f in self._favorites if f in by_id]

    def is_favorite(self, channel_id: str) -> bool:
        return channel_id in self._favorites

    def toggle_favorite(self, channel_id: str) -> bool:
        """Add or remove; returns the new state and publishes FAVORITES_CHANGED."""
        if self.get(channel_id) is None:
            return False
        if channel_id in self._favorites:
            self._favorites.remove(channel_id)
            state = False
        else:
            self._favorites.append(channel_id)
            state = True
        self._bus.publish(Topic.FAVORITES_CHANGED, list(self._favorites))
        return state

    def get(self, channel_id: str) -> Channel | None:
        return next((c for c in self._channels if c.id == channel_id), None)

    def select(self, channel_id: str) -> Channel | None:
        channel = self.get(channel_id)
        if channel is None or channel == self._current:
            return channel
        self._current = channel
        self._bus.publish(Topic.CHANNEL_SELECTED, channel)
        return channel

    def search(self, text: str) -> list[Channel]:
        t = text.strip().lower()
        return [c for c in self._channels if not t or t in c.name.lower() or t in c.description.lower()]
