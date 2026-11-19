"""Planning mensuel : le Markdown d'une page de mois — colonnes Month, une section par semaine qui touche le mois."""

import pytest

from wiki.domain.planning import InvalidMonth, monthly_plan, monthly_title, parse_month


def test_the_title_is_the_month_then_task():
    assert monthly_title(2026, 11) == "2026-11. Task"


def test_a_month_is_read_from_year_dash_month():
    assert parse_month("2026-11") == (2026, 11)


@pytest.mark.parametrize("text", ["", "2026", "2026-13", "2026-00", "novembre", "26-11", "2026-1"])
def test_a_wrong_month_is_refused(text):
    with pytest.raises(InvalidMonth):
        parse_month(text)


def test_the_month_has_three_columns_of_its_own():
    plan = monthly_plan(2026, 11)

    month = plan.split("## Week")[0]
    assert month.startswith("## Month\n")
    for title in ("Début mois", "Fin mois", "Sans récurrence"):
        assert f"::: colonne {title}" in month


def test_every_week_touching_the_month_is_there_even_across_two_months():
    plan = monthly_plan(2026, 10)  # le 1er est un jeudi, le 31 un samedi

    assert "### Week 1 : 28 sept. – 2 oct." in plan
    assert "### Week 5 : 26 oct. – 30 oct." in plan
    assert plan.count("### Week ") == 5


def test_a_week_with_no_working_day_in_the_month_is_left_out():
    plan = monthly_plan(2026, 11)  # le 1er est un dimanche : la semaine du 26 oct. est celle d'octobre

    assert "### Week 1 : 2 nov. – 6 nov." in plan
    assert "### Week 5 : 30 nov. – 4 déc." in plan
    assert plan.count("### Week ") == 5


def test_each_week_has_five_day_columns_from_monday_to_friday():
    plan = monthly_plan(2026, 11)
    week = plan.split("### Week 1")[1].split("### Week 2")[0]

    assert [line for line in week.splitlines() if line.startswith("::: colonne")] == [
        f"::: colonne {day}" for day in ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi")
    ]


def test_days_and_tasks_have_five_empty_checkboxes_each():
    plan = monthly_plan(2026, 11)

    days = plan.split("## Days")[1].split("## Tasks")[0]
    tasks = plan.split("## Tasks")[1]
    assert days.count("- [ ]") == 5 and tasks.count("- [ ]") == 5


def test_a_column_is_never_left_without_a_checkbox_to_type_in():
    plan = monthly_plan(2026, 11)

    for column in plan.split("::: colonne ")[1:]:
        assert "- [ ]" in column.split(":::")[0]
