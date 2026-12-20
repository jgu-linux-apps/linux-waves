"""User data in ~/.local/share/linux-waves/userdata.json: favourite channels, saved SDR receivers, added
Mumble servers and the certificates pinned for them.

Settings (theme, language, levels) live in ~/.config; this file holds things the user collects."""
from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

log = logging.getLogger(__name__)

DEFAULT_FAVORITES = ("cq-dx", "ham-radio")
MAX_RECEIVERS = 50
MAX_SERVERS = 50
MAX_RECENT = 8


@dataclass
class SavedReceiver:
    address: str               # as entered, normalised: host:port
    name: str = ""
    frequency_khz: float = 7145.0
    mode: str = "AM"


@dataclass
class SavedServer:
    host: str
    port: int = 64738
    name: str = ""
    category: str = "private"      # ServerCategory.id chosen by the user


@dataclass
class UserData:
    favorites: list[str] = field(default_factory=lambda: list(DEFAULT_FAVORITES))
    receivers: list[SavedReceiver] = field(default_factory=list)
    servers: list[SavedServer] = field(default_factory=list)       # Mumble servers added by the user
    # certificates pinned on first use ("host:port" -> sha256 hex) for servers without a public CA
    known_certs: dict[str, str] = field(default_factory=dict)
    favorite_servers: list[str] = field(default_factory=list)      # "host:port"
    recent_servers: list[str] = field(default_factory=list)        # "host:port", newest first

    def is_favorite_server(self, address: str) -> bool:
        return address in self.favorite_servers

    def toggle_favorite_server(self, address: str) -> bool:
        if address in self.favorite_servers:
            self.favorite_servers.remove(address)
            return False
        self.favorite_servers.append(address)
        del self.favorite_servers[:-MAX_SERVERS]
        return True

    def note_recent_server(self, address: str) -> None:
        if address in self.recent_servers:
            self.recent_servers.remove(address)
        self.recent_servers.insert(0, address)
        del self.recent_servers[MAX_RECENT:]

    def is_favorite(self, channel_id: str) -> bool:
        return channel_id in self.favorites

    def toggle_favorite(self, channel_id: str) -> bool:
        if channel_id in self.favorites:
            self.favorites.remove(channel_id)
            return False
        self.favorites.append(channel_id)
        return True

    def receiver(self, address: str) -> SavedReceiver | None:
        return next((r for r in self.receivers if r.address == address), None)

    def save_receiver(self, rx: SavedReceiver) -> None:
        old = self.receiver(rx.address)
        if old is not None:
            self.receivers.remove(old)
        self.receivers.insert(0, rx)
        del self.receivers[MAX_RECEIVERS:]

    def server(self, host: str, port: int) -> SavedServer | None:
        return next((s for s in self.servers if s.host == host and s.port == port), None)

    def save_server(self, srv: SavedServer) -> None:
        old = self.server(srv.host, srv.port)
        if old is not None:
            self.servers.remove(old)
        self.servers.insert(0, srv)
        del self.servers[MAX_SERVERS:]

    def remove_server(self, host: str, port: int) -> bool:
        old = self.server(host, port)
        if old is None:
            return False
        self.servers.remove(old)
        return True

    def remove_receiver(self, address: str) -> bool:
        old = self.receiver(address)
        if old is None:
            return False
        self.receivers.remove(old)
        return True


class UserDataStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> UserData:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return UserData()
        except (OSError, ValueError) as exc:
            log.warning("User data unreadable (%s), starting empty", exc)
            return UserData()
        if not isinstance(raw, dict):
            return UserData()
        favs = list(dict.fromkeys(f for f in raw.get("favorites", []) if isinstance(f, str)))
        receivers = []
        for r in raw.get("receivers", []):
            if not isinstance(r, dict) or not isinstance(r.get("address"), str):
                continue
            try:
                receivers.append(SavedReceiver(address=r["address"], name=str(r.get("name", "")),
                                               frequency_khz=float(r.get("frequency_khz", 7145.0)),
                                               mode=str(r.get("mode", "AM"))))
            except (TypeError, ValueError):
                continue
        servers = []
        for r in raw.get("servers", []):
            if not isinstance(r, dict) or not isinstance(r.get("host"), str) or not r["host"].strip():
                continue
            try:
                port = int(r.get("port", 64738))
            except (TypeError, ValueError):
                continue
            if 0 < port < 65536:
                servers.append(SavedServer(host=r["host"].strip(), port=port, name=str(r.get("name", "")),
                                           category=str(r.get("category", "private"))))
        certs = raw.get("known_certs", {})
        certs = {k: v for k, v in certs.items() if isinstance(k, str) and isinstance(v, str)} \
            if isinstance(certs, dict) else {}
        def addresses(key: str, limit: int) -> list[str]:
            vals = raw.get(key, [])
            if not isinstance(vals, list):
                return []
            return list(dict.fromkeys(v for v in vals if isinstance(v, str) and ":" in v))[:limit]
        return UserData(favorites=favs, receivers=receivers[:MAX_RECEIVERS], servers=servers[:MAX_SERVERS],
                        known_certs=certs, favorite_servers=addresses("favorite_servers", MAX_SERVERS),
                        recent_servers=addresses("recent_servers", MAX_RECENT))

    def save(self, data: UserData) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".userdata-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(asdict(data), f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            log.exception("Could not save user data")
            try:
                os.unlink(tmp)
            except OSError:
                pass
