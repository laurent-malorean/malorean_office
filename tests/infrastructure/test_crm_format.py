"""Format d'une action du CRM : une page à elle ; ses champs en propriétés (lisibles et filtrables dans Obsidian), sa
description en texte. Les propriétés ajoutées à la main sont gardées. L'entreprise et le parcours d'une personne :
deux lignes de l'en-tête de sa page."""

from wiki.domain.crm import Action, Career, Project, Stint
from wiki.domain.card_body import Checklist, ChecklistItem, Comment
from wiki.infrastructure.markdown_fs.crm_format import action_file, career_file, project_file, read_action, read_career, read_project

FILE = """---
title: Demande de devis
type: crm-action
personne: '[[jean-dupont]]'
sens: IN
statut: TODO
date: '2026-10-20'
canal: e-mail
auteur: marie
entreprise: NODATA
---
Pour **3** postes.
"""

ACTION = Action("IN", "TODO", "2026-10-20", "Demande de devis", "e-mail", "Pour **3** postes.", "marie", "NODATA", "jean-dupont")


def test_an_action_is_read_from_its_file():
    assert read_action(FILE) == ACTION


def test_a_new_action_file_is_written_whole():
    assert action_file("", ACTION) == FILE


def test_a_changed_action_rewrites_its_fields_in_place_and_keeps_the_others():
    file = FILE.replace("entreprise: NODATA\n", "entreprise: NODATA\npriorite: haute\n")
    changed = Action("IN", "Done", "2026-10-21", "Devis envoyé", "", "", "marie", "NODATA", "jean-dupont")

    assert action_file(file, changed) == (
        "---\ntitle: Devis envoyé\ntype: crm-action\npersonne: '[[jean-dupont]]'\nsens: IN\nstatut: Done\n"
        "date: '2026-10-21'\ncanal:\nauteur: marie\nentreprise: NODATA\npriorite: haute\n---\n"
    )


# --- L'entreprise et le parcours d'une personne, dans l'en-tête de sa page ---

PERSON = """---
title: Jean Dupont
type: crm-personne
fonction: Acheteur
entreprise: '[[globex]]'
parcours: ['[[acme]] · 2024-01-10 → 2026-03-01', '[[globex]] · 2026-03-01 →']
---
Notes.
"""

CAREER = Career("globex", (Stint("acme", "2024-01-10", "2026-03-01"), Stint("globex", "2026-03-01")))


def test_a_career_is_read_from_the_header_of_the_person():
    assert read_career(PERSON) == CAREER
    assert read_career("---\ntitle: Jean\ntype: crm-personne\n---\n") == Career()


def test_a_career_is_written_in_place_notes_and_other_fields_kept():
    alone = PERSON.replace("entreprise: '[[globex]]'\nparcours: ['[[acme]] · 2024-01-10 → 2026-03-01', '[[globex]] · 2026-03-01 →']\n", "")

    assert career_file(alone, CAREER) == PERSON


def test_a_person_back_to_nodata_has_no_company_line_but_keeps_its_career():
    nodata = Career("", (Stint("acme", "2024-01-10", "2026-03-01"),))

    assert career_file(PERSON, nodata) == (
        "---\ntitle: Jean Dupont\ntype: crm-personne\nfonction: Acheteur\n"
        "parcours: ['[[acme]] · 2024-01-10 → 2026-03-01']\n---\nNotes.\n"
    )


# --- Le projet d'une action, et la fiche d'un projet ---


def test_the_project_of_an_action_is_read_and_written_as_a_link_in_its_header():
    with_project = FILE.replace("entreprise: NODATA\n", "entreprise: NODATA\nprojet: '[[refonte-du-site]]'\n")

    assert read_action(with_project).project == "refonte-du-site"
    assert action_file(FILE, Action("IN", "TODO", "2026-10-20", "Demande de devis", "e-mail", "Pour **3** postes.", "marie", "NODATA",
                                    "jean-dupont", "refonte-du-site")) == with_project


def test_an_action_without_project_gets_no_project_line_and_losing_it_removes_the_line():
    assert "projet" not in action_file("", ACTION)
    with_project = FILE.replace("entreprise: NODATA\n", "entreprise: NODATA\nprojet: '[[refonte-du-site]]'\n")

    assert action_file(with_project, ACTION) == FILE


PROJECT = "---\ntitle: Refonte du site\ntype: crm-projet\ncouleur: bleu\n---\n"


def test_a_project_is_read_from_its_file_and_written_in_place():
    assert read_project(PROJECT) == Project("Refonte du site", "bleu")
    assert project_file("", Project("Refonte du site", "bleu")) == PROJECT
    assert project_file(PROJECT.replace("couleur: bleu\n", "couleur: bleu\npriorite: haute\n"), Project("Site 2027", "rouge")) == (
        "---\ntitle: Site 2027\ntype: crm-projet\ncouleur: rouge\npriorite: haute\n---\n"
    )


WITH_CHECKLISTS = FILE + """
#### Checklist : Préparation
- [x] Lire le brief
- [ ] Chiffrer

#### Checklist : Envoi
- [ ] Relire
"""

CHECKLISTS = (
    Checklist("Préparation", (ChecklistItem("Lire le brief", True), ChecklistItem("Chiffrer"))),
    Checklist("Envoi", (ChecklistItem("Relire"),)),
)


def test_the_checklists_of_an_action_are_read_after_its_description():
    action = read_action(WITH_CHECKLISTS)
    assert action.description == "Pour **3** postes."
    assert action.checklists == CHECKLISTS


def test_the_checklists_of_an_action_are_written_after_its_description():
    from dataclasses import replace

    assert action_file("", replace(ACTION, checklists=CHECKLISTS)) == WITH_CHECKLISTS


def test_an_action_with_checklists_and_no_description_round_trips():
    from dataclasses import replace

    action = replace(ACTION, description="", checklists=CHECKLISTS)
    assert read_action(action_file("", action)) == action


WITH_COMMENTS = WITH_CHECKLISTS + """
#### Commentaires
- **laurent** · 2026-11-02 10:12 · Relancé par téléphone
  Rappeler jeudi
- **clé chatgpt** · 2026-11-02 11:00 · Devis envoyé
"""

COMMENTS = (Comment("laurent", "2026-11-02 10:12", "Relancé par téléphone\nRappeler jeudi"), Comment("clé chatgpt", "2026-11-02 11:00", "Devis envoyé"))


def test_the_comments_of_an_action_are_read_after_its_checklists():
    action = read_action(WITH_COMMENTS)
    assert action.checklists == CHECKLISTS
    assert action.comments == COMMENTS


def test_the_comments_of_an_action_are_written_after_its_checklists():
    from dataclasses import replace

    assert action_file("", replace(ACTION, checklists=CHECKLISTS, comments=COMMENTS)) == WITH_COMMENTS


def test_an_action_with_comments_and_no_checklist_round_trips():
    from dataclasses import replace

    action = replace(ACTION, comments=COMMENTS)
    assert read_action(action_file("", action)) == action


def test_a_comment_with_a_blank_line_round_trips_like_on_a_kanban_card():
    from dataclasses import replace

    action = replace(ACTION, comments=(Comment("laurent", "2026-11-02 10:12", "Premier paragraphe\n\nSecond paragraphe"),))
    assert read_action(action_file("", action)) == action


def test_the_rank_of_an_action_is_a_property_written_in_place_and_removed_without_rank():
    from dataclasses import replace

    ranked = action_file(FILE, replace(ACTION, rank=2))
    assert "rang: '2'\n" in ranked or "rang: 2\n" in ranked
    assert read_action(ranked).rank == 2
    assert "rang" not in action_file(ranked, replace(ACTION, rank=None))


def test_a_checklist_written_after_the_comments_is_still_a_checklist_like_on_a_kanban_card():
    file = FILE + """
#### Commentaires
- **laurent** · 2026-11-02 10:12 · Relancé

#### Checklist : Après
- [ ] Rappeler
"""
    action = read_action(file)
    assert [c.name for c in action.checklists] == ["Après"]
    assert [c.text for c in action.comments] == ["Relancé"]
    assert read_action(action_file("", action)) == action  # écrite puis relue : rien ne se perd


CRM_FILE = "---\ntitle: Clients\ntype: crm\n---\nIntro.\n"


def test_the_steps_of_a_crm_default_to_progress_and_waiting_for_until_it_chooses_its_own():
    from wiki.domain.crm import DEFAULT_STEPS
    from wiki.infrastructure.markdown_fs.crm_format import read_steps

    assert read_steps(CRM_FILE) == DEFAULT_STEPS


def test_the_steps_are_written_in_the_header_in_order_and_the_rest_of_the_page_is_kept():
    from wiki.infrastructure.markdown_fs.crm_format import read_steps, steps_file

    file = steps_file(CRM_FILE, ("À chiffrer", "Devis envoyé"))

    assert "etapes: [À chiffrer, Devis envoyé]\n" in file
    assert file.endswith("---\nIntro.\n") and "type: crm" in file
    assert read_steps(file) == ("À chiffrer", "Devis envoyé")


def test_a_crm_can_choose_to_have_no_step_at_all():
    from wiki.infrastructure.markdown_fs.crm_format import read_steps, steps_file

    assert read_steps(steps_file(CRM_FILE, ())) == ()
