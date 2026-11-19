"""Planning mensuel : le Markdown de la page d'un mois — « Month » (3 colonnes), « Week » (une sous-section par semaine
qui touche le mois, 5 colonnes du lundi au vendredi), « Days » et « Tasks » (cinq cases vides)."""

from __future__ import annotations

import re
from datetime import date, timedelta

DAYS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi")
MONTH_COLUMNS = ("Début mois", "Fin mois", "Sans récurrence")
_MONTH = re.compile(r"^(\d{4})-(\d{2})$")
_SHORT_MONTHS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
_EMPTY = "- [ ]"


class InvalidMonth(ValueError):
    pass


def parse_month(text: str) -> tuple[int, int]:
    """« 2026-11 » → (2026, 11) ; tout autre texte est refusé."""
    found = _MONTH.match(text.strip())
    if not found or not 1 <= int(found.group(2)) <= 12:
        raise InvalidMonth(f"« {text} » n'est pas un mois (attendu : AAAA-MM)")
    return int(found.group(1)), int(found.group(2))


def monthly_title(year: int, month: int) -> str:
    return f"{year}-{month:02d}. Task"


def _columns(titles: tuple[str, ...]) -> str:
    """Des colonnes, chacune avec une case vide où écrire."""
    parts = [f"::: colonne {title}\n\n{_EMPTY}" for title in titles]
    return ":::colonnes\n\n" + "\n\n".join(parts) + "\n\n:::"


def _short(day: date) -> str:
    return f"{day.day} {_SHORT_MONTHS[day.month - 1]}"


def _mondays(year: int, month: int) -> list[date]:
    """Les lundis des semaines dont un jour ouvré (lundi à vendredi) est dans le mois."""
    first = date(year, month, 1)
    last = (date(year + (month == 12), month % 12 + 1, 1)) - timedelta(days=1)
    monday = first - timedelta(days=first.weekday())
    mondays = []
    while monday <= last:
        friday = monday + timedelta(days=4)
        if friday >= first:
            mondays.append(monday)
        monday += timedelta(days=7)
    return [m for m in mondays if any((m + timedelta(days=d)).month == month for d in range(5))]


def monthly_plan(year: int, month: int) -> str:
    weeks = [
        f"### Week {n} : {_short(monday)} – {_short(monday + timedelta(days=4))}\n\n{_columns(DAYS)}"
        for n, monday in enumerate(_mondays(year, month), start=1)
    ]
    five = "\n".join([_EMPTY] * 5)
    sections = [
        "## Month\n\n" + _columns(MONTH_COLUMNS),
        "## Week\n\n" + "\n\n".join(weeks),
        f"## Days\n\n{five}",
        f"## Tasks\n\n{five}",
    ]
    return "\n\n".join(sections) + "\n"
