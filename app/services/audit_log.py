from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(slots=True)
class ChangeEntry:
    timestamp: datetime
    user: str
    description: str


class AuditLog:
    """Registro de cambios manuales (Fase 4)."""

    def __init__(self) -> None:
        self._entries: list[ChangeEntry] = []

    @property
    def entries(self) -> tuple[ChangeEntry, ...]:
        return tuple(self._entries)

    def add(self, user: str, description: str) -> None:
        clean_user = user.strip() or "LOCAL_USER"
        clean_description = description.strip()
        if not clean_description:
            return

        self._entries.append(
            ChangeEntry(
                timestamp=datetime.now(timezone.utc),
                user=clean_user,
                description=clean_description,
            )
        )

    def clear(self) -> None:
        self._entries.clear()
