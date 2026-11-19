"""CRM : une action (IN, OUT) avec un statut, une page à elle ; ses champs sont les propriétés de sa page, sa description
son texte. Règles de création, de modification et ordre d'affichage."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from wiki.domain.crm import (
    PROJECT_COLORS,
    Action,
    Career,
    InvalidAction,
    InvalidCompanyChange,
    InvalidProject,
    action_changes,
    is_due_today,
    late_days,
    Project,
    LEGACY_COLORS,
    next_color,
    palette_color,
    Stint,
    change_company,
    stint_from,
    stint_text,
    action_of,
    action_properties,
    initial_status,
    is_open,
    ordered,
    updated,
)
from wiki.domain.model import Page, PageId, Property


def action(**fields):
    base = {"direction": "OUT", "status": "Done", "date": "2026-10-26", "title": "Appel pour proposer une démo"}
    return Action(**{**base, **fields})


def test_an_action_has_a_direction_a_status_a_date_and_a_title():
    a = action(channel="appel", description="Intéressé.\n", author="laurent", company="Globex", person="jean-dupont")

    assert (a.direction, a.status, a.date, a.title) == ("OUT", "Done", "2026-10-26", "Appel pour proposer une démo")
    assert (a.channel, a.description, a.author, a.company, a.person) == ("appel", "Intéressé.", "laurent", "Globex", "jean-dupont")


@pytest.mark.parametrize("fields", [
    {"direction": "SIDE"},
    {"status": "  "},
    {"date": "2026-10-32"},
    {"date": "26/10/2026"},
    {"title": "  "},
    {"channel": "pigeon"},
])
def test_an_action_refuses_what_is_not_allowed(fields):
    with pytest.raises(InvalidAction):
        action(**fields)


def test_a_title_holds_on_one_line():
    assert action(title="Appel\n  pour  une démo").title == "Appel pour une démo"


def test_an_in_action_is_born_todo_an_out_action_done_unless_chosen():
    assert initial_status("IN", "Done") == "TODO"
    assert initial_status("OUT") == "Done"
    assert initial_status("OUT", "WaitingFor") == "WaitingFor"


def test_an_action_without_direction_is_born_in_the_chosen_status_todo_otherwise():
    assert initial_status("", "Progress") == "Progress"
    assert initial_status("") == "TODO"


def test_an_action_may_have_no_direction_and_its_page_then_has_no_direction_property():
    a = action(direction="")

    assert a.direction == ""
    assert "sens" not in action_properties(a)
    page = Page(PageId.parse("accueil/clients/actions/x"), a.title, (),
                properties=tuple(Property(k, v) for k, v in action_properties(a).items()))
    assert action_of(page) == a


def test_an_action_may_have_a_color_of_the_project_palette_kept_in_its_properties():
    a = action(color="turquoise")

    assert action_properties(a)["couleur"] == "turquoise"
    assert "couleur" not in action_properties(action())
    page = Page(PageId.parse("accueil/clients/actions/x"), a.title, (),
                properties=tuple(Property(k, v) for k, v in action_properties(a).items()))
    assert action_of(page) == a
    with pytest.raises(InvalidAction):
        action(color="chartreuse")


def test_an_action_written_with_an_unknown_color_by_hand_is_read_without_color():
    properties = {**action_properties(action()), "couleur": "chartreuse"}
    page = Page(PageId.parse("accueil/clients/actions/x"), "T", (), properties=tuple(Property(k, v) for k, v in properties.items()))

    assert action_of(page).color == ""


def test_an_action_has_tags_kept_in_one_property_without_duplicates():
    a = action(tags=("Urgent", " Site  mobile ", "urgent"))

    assert a.tags == ("Urgent", "Site mobile")
    assert action_properties(a)["tags"] == "Urgent, Site mobile"
    assert "tags" not in action_properties(action())
    page = Page(PageId.parse("accueil/clients/actions/x"), a.title, (),
                properties=tuple(Property(k, v) for k, v in action_properties(a).items()))
    assert action_of(page) == a
    with pytest.raises(InvalidAction):
        action(tags=("a, b",))


def test_everything_but_done_and_cancel_is_open():
    assert [is_open(s) for s in ("TODO", "Progress", "WaitingFor", "Devis envoyé", "Done", "Cancel")] == [True, True, True, True, False, False]


def test_actions_are_shown_open_first_then_closed_each_from_the_most_recent():
    actions = [action(date=d, status=s) for d, s in
               [("2026-10-01", "Done"), ("2026-10-20", "TODO"), ("2026-10-10", "Cancel"), ("2026-10-05", "WaitingFor")]]

    assert [(a.date, a.status) for a in ordered(actions)] == [
        ("2026-10-20", "TODO"), ("2026-10-05", "WaitingFor"), ("2026-10-10", "Cancel"), ("2026-10-01", "Done"),
    ]


def test_an_updated_action_keeps_its_author_company_and_person():
    before = action(author="laurent", company="Globex", person="jean-dupont")

    after = updated(before, action(status="Cancel", title="Démo annulée", author="marie", company="Acme", person="x"))

    assert after == action(status="Cancel", title="Démo annulée", author="laurent", company="Globex", person="jean-dupont")


def test_an_action_is_the_properties_and_text_of_its_page():
    a = action(channel="appel", description="Intéressé.", author="laurent", company="NODATA", person="jean-dupont")

    properties = action_properties(a)
    page = Page(PageId.parse("accueil/clients/actions/x"), a.title, (), markdown="Intéressé.\n",
                properties=tuple(Property(k, v) for k, v in properties.items()))

    assert list(properties.items()) == [
        ("type", "crm-action"), ("personne", "[[jean-dupont]]"), ("sens", "OUT"), ("statut", "Done"),
        ("date", "2026-10-26"), ("canal", "appel"), ("auteur", "laurent"), ("entreprise", "NODATA"),
    ]
    assert action_of(page) == a


def test_a_page_with_an_unreadable_action_raises():
    page = Page(PageId.parse("accueil/clients/actions/x"), "X", (), properties=(Property("statut", "Fini"),))

    with pytest.raises(InvalidAction):
        action_of(page)


# --- Entreprises : l'entreprise d'une personne et son parcours ---


def test_a_stint_is_written_and_read_back():
    assert stint_text(Stint("acme", "2024-01-10", "2026-03-01")) == "[[acme]] · 2024-01-10 → 2026-03-01"
    assert stint_text(Stint("globex", "2026-03-01")) == "[[globex]] · 2026-03-01 →"
    assert stint_from("[[acme]] · 2024-01-10 → 2026-03-01") == Stint("acme", "2024-01-10", "2026-03-01")
    assert stint_from("[[globex]] · 2026-03-01 →") == Stint("globex", "2026-03-01")
    assert stint_from("n'importe quoi") is None


def test_joining_a_company_closes_the_previous_one_the_same_day():
    career = change_company(Career(), "acme", "2024-01-10")
    career = change_company(career, "globex", "2026-03-01")

    assert career == Career("globex", (Stint("acme", "2024-01-10", "2026-03-01"), Stint("globex", "2026-03-01")))


def test_leaving_for_nodata_closes_the_company_and_leaves_none():
    career = change_company(change_company(Career(), "acme", "2024-01-10"), "", "2026-03-01")

    assert career == Career("", (Stint("acme", "2024-01-10", "2026-03-01"),))


def test_the_same_company_or_a_bad_date_is_refused():
    career = change_company(Career(), "acme", "2024-01-10")

    with pytest.raises(InvalidCompanyChange):
        change_company(career, "acme", "2026-03-01")
    with pytest.raises(InvalidCompanyChange):
        change_company(career, "globex", "hier")
    with pytest.raises(InvalidCompanyChange):
        change_company(career, "globex", "2020-01-01")  # avant d'y être entrée


def test_a_company_joined_without_a_stint_written_by_hand_still_closes_cleanly():
    """Une personne rattachée à la main (propriété « entreprise » sans parcours) : son départ n'invente pas de date."""
    career = change_company(Career("acme"), "globex", "2026-03-01")

    assert career == Career("globex", (Stint("globex", "2026-03-01"),))


# --- Les projets : un nom, une couleur parmi 10, que plusieurs projets peuvent partager ---


def test_the_palette_has_ten_distinct_colors():
    assert len(PROJECT_COLORS) == 10
    assert len(set(PROJECT_COLORS)) == 10


def test_a_new_project_gets_the_least_used_color_the_first_one_on_a_tie():
    assert next_color([]) == PROJECT_COLORS[0]
    assert next_color([PROJECT_COLORS[0], PROJECT_COLORS[2]]) == PROJECT_COLORS[1]
    assert next_color(PROJECT_COLORS) == PROJECT_COLORS[0]  # toutes prises une fois : on recommence
    assert next_color([*PROJECT_COLORS, PROJECT_COLORS[0]]) == PROJECT_COLORS[1]


def test_a_color_removed_from_the_palette_reads_as_the_closest_one():
    assert palette_color("corail") == "rouge"
    assert palette_color("bleu") == "bleu"
    assert palette_color("inconnue") == ""
    assert all(target in PROJECT_COLORS for target in LEGACY_COLORS.values())


def test_a_project_has_a_name_and_a_color_of_the_palette():
    project = Project("  Refonte   du site ", "bleu")

    assert (project.title, project.color) == ("Refonte du site", "bleu")
    with pytest.raises(InvalidProject, match="nom"):
        Project("  ", "bleu")
    with pytest.raises(InvalidProject, match="couleur"):
        Project("Refonte", "fuchsiaa")


def test_an_action_may_belong_to_one_project_written_as_a_link():
    belonging = action(project="refonte-du-site")

    assert action_properties(belonging)["projet"] == "[[refonte-du-site]]"
    assert action_of(Page(PageId.parse("a/b"), "T", (), properties=tuple(Property(n, v) for n, v in action_properties(belonging).items()),
                          markdown="")).project == "refonte-du-site"


def test_an_action_without_project_writes_no_project_property():
    assert "projet" not in action_properties(action())
    assert action().project == ""


def test_late_days_counts_whole_days_after_the_date_for_an_open_action_only():
    def action(status, day):
        return Action(title="t", direction="IN", status=status, date=day)

    assert late_days(action("TODO", "2026-10-26"), "2026-10-26") == 0  # le jour même : pas encore en retard
    assert late_days(action("Progress", "2026-10-25"), "2026-10-26") == 1
    assert late_days(action("WaitingFor", "2026-10-01"), "2026-10-26") == 25
    assert late_days(action("TODO", "2026-10-27"), "2026-10-26") == 0
    assert late_days(action("Done", "2026-10-01"), "2026-10-26") == 0
    assert late_days(action("Cancel", "2026-10-01"), "2026-10-26") == 0


def test_an_open_action_dated_today_is_due_today():
    def action(status, day):
        return Action(title="t", direction="IN", status=status, date=day)

    assert is_due_today(action("TODO", "2026-10-26"), "2026-10-26")
    assert not is_due_today(action("Done", "2026-10-26"), "2026-10-26")
    assert not is_due_today(action("TODO", "2026-10-25"), "2026-10-26")


def test_action_changes_names_only_a_changed_status_or_date():
    def action(status, day, title="t"):
        return Action(title=title, direction="IN", status=status, date=day)

    assert action_changes(action("TODO", "2026-10-20"), action("Progress", "2026-10-20", "autre")) == [("status", "TODO", "Progress")]
    assert action_changes(action("TODO", "2026-10-20"), action("Done", "2026-10-27")) == [
        ("status", "TODO", "Done"), ("date", "2026-10-20", "2026-10-27")]
    assert action_changes(action("TODO", "2026-10-20"), action("TODO", "2026-10-20", "autre")) == []


LATE_CASES = json.loads((Path(__file__).parents[1] / "interface" / "late-cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", LATE_CASES, ids=lambda c: f"{c['status']} {c['date']} le {c['today']}")
def test_the_lateness_rule_gives_the_same_results_as_the_interface_on_the_same_cases(case):
    """La règle du retard est écrite deux fois (ici, et dans web/crm-model.js) : les deux lisent les mêmes cas."""
    action = Action(title="t", direction="IN", status=case["status"], date=case["date"])

    assert late_days(action, case["today"]) == case["late_days"]
    assert is_due_today(action, case["today"]) == case["due_today"]


# --- Les commentaires d'une action : signés et datés par le wiki ---

from wiki.domain.kanban import Comment, ForeignComment  # noqa: E402
from wiki.domain.crm import sign_action_comments  # noqa: E402

NOW = "2026-11-02 14:30"
MINE = Comment("laurent", "2026-11-01 09:00", "Premier appel")
OTHERS = Comment("clé chatgpt", "2026-11-01 10:00", "Devis envoyé")


def test_a_new_comment_is_signed_and_dated_by_the_wiki_whatever_its_writer_says():
    signed = sign_action_comments((MINE,), (MINE, Comment("quelqu'un d'autre", "1999-01-01 00:00", "Relance")), "laurent", NOW)
    assert signed == (MINE, Comment("laurent", NOW, "Relance"))


def test_the_author_edits_and_deletes_their_own_comments_but_the_date_stays():
    assert sign_action_comments((MINE,), (Comment("laurent", MINE.date, "Premier appel, sans réponse"),), "laurent", NOW) == (
        Comment("laurent", MINE.date, "Premier appel, sans réponse"),
    )
    assert sign_action_comments((MINE, OTHERS), (OTHERS,), "laurent", NOW) == (OTHERS,)


def test_the_comment_of_someone_else_is_neither_edited_nor_deleted():
    with pytest.raises(ForeignComment):
        sign_action_comments((OTHERS,), (Comment("clé chatgpt", OTHERS.date, "Autre texte"),), "laurent", NOW)
    with pytest.raises(ForeignComment):
        sign_action_comments((OTHERS,), (), "laurent", NOW)


# --- Le rang d'une action : sa place choisie à la main dans la colonne de son statut ---


def test_an_action_has_no_rank_until_one_is_chosen_and_it_is_kept_in_its_properties():
    plain = Action("OUT", "TODO", "2026-11-02", "Appeler")
    ranked = Action("OUT", "TODO", "2026-11-02", "Appeler", rank=3)

    assert plain.rank is None
    assert "rang" not in action_properties(plain)
    assert action_properties(ranked)["rang"] == "3"


def test_the_rank_is_read_from_the_properties_and_an_unreadable_one_is_ignored():
    page = lambda rang: Page(PageId.parse("c/actions/a"), "Appeler", (), properties=(
        Property("type", "crm-action"), Property("sens", "OUT"), Property("statut", "TODO"), Property("date", "2026-11-02"), *rang))

    assert action_of(page((Property("rang", "3"),))).rank == 3
    assert action_of(page((Property("rang", "premier"),))).rank is None
    assert action_of(page(())).rank is None


def test_changing_the_status_clears_the_rank_but_a_plain_edit_keeps_it():
    ranked = Action("OUT", "TODO", "2026-11-02", "Appeler", rank=3)

    assert updated(ranked, replace(ranked, title="Rappeler")).rank == 3
    assert updated(ranked, replace(ranked, status="Progress")).rank is None


# --- Les étapes d'un CRM : entre TODO et Done, des colonnes à lui ---

from wiki.domain.crm import DEFAULT_STEPS, InvalidSteps, check_steps, statuses_of  # noqa: E402


def test_the_statuses_of_a_crm_are_todo_its_steps_then_done_and_cancel():
    assert DEFAULT_STEPS == ("Progress", "WaitingFor")
    assert statuses_of(DEFAULT_STEPS) == ("TODO", "Progress", "WaitingFor", "Done", "Cancel")
    assert statuses_of(("À chiffrer", "Devis envoyé")) == ("TODO", "À chiffrer", "Devis envoyé", "Done", "Cancel")
    assert statuses_of(()) == ("TODO", "Done", "Cancel")


def test_an_action_takes_any_one_line_status_the_crm_validates_which_ones_exist():
    assert action(status="Devis envoyé").status == "Devis envoyé"
    assert action(status="  À chiffrer ").status == "À chiffrer"


def test_steps_are_cleaned_and_refused_when_they_clash_with_the_fixed_columns_or_each_other():
    assert check_steps([" À chiffrer ", "Devis   envoyé"]) == ("À chiffrer", "Devis envoyé")
    assert check_steps([]) == ()
    for bad in (["TODO"], ["done"], ["Cancel"], ["À chiffrer", "à CHIFFRER"], [" "], ["x" * 41], ["a\nb"]):
        with pytest.raises(InvalidSteps):
            check_steps(bad)
