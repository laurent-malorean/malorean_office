"""Un jour du calendrier, écrit « AAAA-MM-JJ » : la date d'une action du CRM, l'échéance d'une carte de Kanban."""

from __future__ import annotations

import re
from datetime import date

_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_day(text: str) -> bool:
    """Vrai pour un vrai jour (2026-10-26) ; faux pour 2026-02-30, 26/10/2026 ou un texte quelconque."""
    if not _DAY.match(text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True
