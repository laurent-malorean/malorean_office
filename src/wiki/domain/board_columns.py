"""Les colonnes d'un tableau : celles d'un Kanban, et les étapes d'un CRM (les colonnes de son Kanban entre TODO et Done). On
les ajoute, les renomme, les retire, les réordonne en donnant la liste voulue ; une colonne renommée garde ses cartes."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ColumnChange:
    """Une colonne de la liste voulue : son nom, et was : le nom qu'elle portait (renommée) ; None : une colonne neuve."""

    name: str
    was: str | None = None


@dataclass(frozen=True)
class ColumnPlan:
    """Ce que change la liste voulue : les colonnes dans l'ordre, les renommées (ancien nom → nouveau), les retirées."""

    names: tuple[str, ...]
    renames: dict[str, str]
    removed: tuple[str, ...]


def column_names(names: Sequence[str], error: type[ValueError], what: str = "une colonne", max_length: int | None = None,
                 fixed: Sequence[str] = ()) -> tuple[str, ...]:
    """Les noms de colonnes, nettoyés (espaces en trop retirés) ; error si l'un est vide, sur plusieurs lignes, trop long, en
    double (la casse ne compte pas) ou porte le nom d'une colonne fixe."""
    reserved = {name.casefold() for name in fixed}
    kept: list[str] = []
    for raw in names:
        name = " ".join(raw.split())
        if not name or "\n" in raw or "\r" in raw:
            raise error(f"{what} tient sur une ligne et n'est pas vide")
        if max_length is not None and len(name) > max_length:
            raise error(f"« {name[:20]}… » est trop longue (au plus {max_length} caractères)")
        if name.casefold() in reserved:
            raise error(f"« {name} » est une colonne fixe ({', '.join(fixed)})")
        if any(name.casefold() == other.casefold() for other in kept):
            raise error(f"« {name} » est en double")
        kept.append(name)
    return tuple(kept)


def column_plan(old: Sequence[str], changes: Sequence[ColumnChange], names: tuple[str, ...], error: type[ValueError],
                what: str = "une colonne", where: str = "ce tableau") -> ColumnPlan:
    """Le plan d'un changement de colonnes (names : les noms voulus, déjà vérifiés, dans l'ordre de changes) ; error si une
    colonne renommée n'existait pas, ou si un nom est pris par une autre colonne (les renommages se mêleraient : en deux fois)."""
    for change in changes:
        if change.was is not None and change.was not in old:
            raise error(f"« {change.was} » n'est pas {what} de {where}")
        if change.name in old and change.was != change.name:
            raise error(f"« {change.name} » est déjà {what} de {where} : renommez ou retirez-la d'abord, en deux fois")
    kept = {change.was for change in changes if change.was is not None}
    renames = {change.was: name for name, change in zip(names, changes, strict=True) if change.was and change.was != name}
    return ColumnPlan(names, renames, tuple(column for column in old if column not in kept))
