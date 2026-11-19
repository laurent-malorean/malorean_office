"""Les colonnes d'un tableau : celles d'un Kanban et les étapes d'un CRM changent de la même façon. On donne la liste voulue,
chaque colonne avec le nom qu'elle portait ; une colonne renommée garde ses cartes."""

import pytest

from wiki.domain.board_columns import ColumnChange, ColumnPlan, column_names, column_plan


class Refused(ValueError):
    pass


def test_names_are_trimmed_lines_without_duplicates_nor_fixed_ones():
    assert column_names([" À  faire ", "Fait"], Refused) == ("À faire", "Fait")
    for bad in ([" "], ["a\nb"], ["Fait", "fait"], ["TODO"], ["x" * 41]):
        with pytest.raises(Refused):
            column_names(bad, Refused, max_length=40, fixed=("TODO",))


def test_a_plan_says_which_columns_are_renamed_and_which_are_removed():
    changes = [ColumnChange("Fait"), ColumnChange("En revue", "En cours"), ColumnChange("À faire", "À faire")]

    plan = column_plan(("À faire", "En cours", "Bloqué"), changes, ("Fait", "En revue", "À faire"), Refused)

    assert plan == ColumnPlan(("Fait", "En revue", "À faire"), {"En cours": "En revue"}, ("Bloqué",))


def test_a_plan_refuses_an_unknown_column_and_a_name_taken_by_another_one():
    with pytest.raises(Refused, match="n'est pas une colonne de ce tableau"):
        column_plan(("À faire",), [ColumnChange("X", "Inconnue")], ("X",), Refused)
    with pytest.raises(Refused, match="en deux fois"):
        column_plan(("À faire", "Fait"), [ColumnChange("Fait", "À faire")], ("Fait",), Refused)
