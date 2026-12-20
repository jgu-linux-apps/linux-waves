"""Passwords in the GNOME keyring (Secret Service, through libsecret), never in a file or a log.

Used for the FRN account password. If the keyring is not available the password is simply not remembered:
the user types it again next time."""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

try:
    import gi
    gi.require_version("Secret", "1")
    from gi.repository import Secret
except (ImportError, ValueError):            # gir1.2-secret-1 missing
    Secret = None

SCHEMA_NAME = "com.jgu.LinuxWaves.FRN"


def _schema():
    return Secret.Schema.new(SCHEMA_NAME, Secret.SchemaFlags.NONE,
                             {"service": Secret.SchemaAttributeType.STRING,
                              "account": Secret.SchemaAttributeType.STRING})


class KeyringStore:
    """store/lookup/clear one password per (service, account). All methods swallow keyring errors."""

    @property
    def available(self) -> bool:
        return Secret is not None

    def store(self, service: str, account: str, password: str) -> bool:
        if Secret is None or not account or not password:
            return False
        try:
            return bool(Secret.password_store_sync(_schema(), {"service": service, "account": account},
                                                   Secret.COLLECTION_DEFAULT,
                                                   f"Linux Waves – {service} ({account})", password, None))
        except Exception as exc:                 # no keyring daemon, locked and dismissed, …
            log.info("keyring: password not stored (%s)", type(exc).__name__)
            return False

    def lookup(self, service: str, account: str) -> str:
        if Secret is None or not account:
            return ""
        try:
            return Secret.password_lookup_sync(_schema(), {"service": service, "account": account}, None) or ""
        except Exception as exc:
            log.info("keyring: lookup failed (%s)", type(exc).__name__)
            return ""

    def clear(self, service: str, account: str) -> None:
        if Secret is None or not account:
            return
        try:
            Secret.password_clear_sync(_schema(), {"service": service, "account": account}, None)
        except Exception as exc:
            log.info("keyring: clear failed (%s)", type(exc).__name__)


class MemoryStore:
    """For tests: same interface, nothing leaves the process."""

    def __init__(self) -> None:
        self.data: dict[tuple[str, str], str] = {}
        self.available = True

    def store(self, service: str, account: str, password: str) -> bool:
        self.data[(service, account)] = password
        return True

    def lookup(self, service: str, account: str) -> str:
        return self.data.get((service, account), "")

    def clear(self, service: str, account: str) -> None:
        self.data.pop((service, account), None)
