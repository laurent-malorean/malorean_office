"""L'horloge du wiki : la seule lecture de l'heure de la machine dans l'application. Un cas d'usage la reçoit (port
Clock) et l'a par défaut ; un test lui en donne une arrêtée."""

from __future__ import annotations

from datetime import datetime


class SystemClock:
    def today(self) -> str:
        return datetime.now().strftime("%Y-%m-%d")

    def now(self) -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M")


SYSTEM_CLOCK = SystemClock()
