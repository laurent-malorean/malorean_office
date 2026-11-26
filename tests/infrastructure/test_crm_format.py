"""Format d'une action du CRM : une page à elle ; ses champs en propriétés (lisibles et filtrables dans Obsidian), sa
description en texte. Les propriétés ajoutées à la main sont gardées. L'entreprise et le parcours d'une personne :
deux lignes de l'en-tête de sa page."""

from wiki.domain.crm import Action, ActionPerson, Career, Project, Stint
from wiki.domain.card_body import Checklist, ChecklistItem, Comment
from wiki.infrastructure.markdown_fs.crm_format import action_file, career_file, project_file, read_action, read_career, read_project

FILE = """---
type: crm-action
personnes: ['[[jean-dupont]]']
statut: TODO
date: '2026-10-20'
canal: e-mail
---
# Demande de devis

Pour **3** postes.
"""

TITLE_FILE = FILE.replace("---\ntype:", "---\ntitle: Demande de devis\ntype:", 1).replace("# Demande de devis\n\n", "")
LEGACY_FILE = (FILE.replace("---\ntype:", "---\ntitle: Demande de devis\ntype:", 1).replace("# Demande de devis\n\n", "")
               .replace("personnes: ['[[jean-dupont]]']", "personne: '[[jean-dupont]]'").replace("canal: e-mail\n", "canal: e-mail\nsens: IN\nauteur: marie\nentreprise: NODATA\n"))

ACTION = Action("TODO", "2026-10-20", "Demande de devis", "e-mail", "Pour **3** postes.", (ActionPerson("jean-dupont"),))


def test_an_action_is_read_from_its_file():
    assert read_action(FILE) == ACTION


def test_an_action_written_by_an_older_version_with_a_title_property_is_still_read():
    assert read_action(TITLE_FILE) == ACTION


def test_an_action_written_by_an_older_version_gets_its_title_as_a_heading_when_it_is_written():
    assert action_file(TITLE_FILE, ACTION) == FILE


def test_a_new_action_file_is_written_whole():
    assert action_file("", ACTION) == FILE


def test_a_changed_action_rewrites_its_fields_in_place_and_keeps_the_others():
    file = FILE.replace("canal: e-mail\n", "canal: e-mail\npriorite: haute\n")
    changed = Action("Done", "2026-10-21", "Devis envoyé", "", "", (ActionPerson("jean-dupont"),))

    assert action_file(file, changed) == (
        "---\ntype: crm-action\npersonnes: ['[[jean-dupont]]']\nstatut: Done\n"
        "date: '2026-10-21'\npriorite: haute\n---\n# Devis envoyé\n"
    )


# --- L'entreprise et le parcours d'une personne, dans l'en-tête de sa page ---

PERSON = """---
type: crm-personne
fonction: Acheteur
entreprise: '[[globex]]'
parcours: ['[[acme]] · 2024-01-10 → 2026-03-01', '[[globex]] · 2026-03-01 →']
---
# Jean Dupont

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
        "---\ntype: crm-personne\nfonction: Acheteur\n"
        "parcours: ['[[acme]] · 2024-01-10 → 2026-03-01']\n---\n# Jean Dupont\n\nNotes.\n"
    )


# --- Le projet d'une action, et la fiche d'un projet ---


def test_the_project_of_an_action_is_read_and_written_as_a_link_in_its_header():
    with_project = FILE.replace("canal: e-mail\n", "canal: e-mail\nprojet: '[[refonte-du-site]]'\n")

    assert read_action(with_project).project == "refonte-du-site"
    assert action_file(FILE, Action("TODO", "2026-10-20", "Demande de devis", "e-mail", "Pour **3** postes.", (ActionPerson("jean-dupont"),), "refonte-du-site")) == with_project


def test_an_action_without_project_gets_no_project_line_and_losing_it_removes_the_line():
    assert "projet" not in action_file("", ACTION)
    with_project = FILE.replace("canal: e-mail\n", "canal: e-mail\nprojet: '[[refonte-du-site]]'\n")

    assert action_file(with_project, ACTION) == FILE


PROJECT = "---\ntype: crm-projet\ncouleur: bleu\n---\n# Refonte du site\n"


def test_a_project_is_read_from_its_file_and_written_in_place():
    assert read_project(PROJECT) == Project("Refonte du site", "bleu")
    assert project_file("", Project("Refonte du site", "bleu")) == PROJECT
    assert project_file(PROJECT.replace("couleur: bleu\n", "couleur: bleu\npriorite: haute\n"), Project("Site 2027", "rouge")) == (
        "---\ntype: crm-projet\ncouleur: rouge\npriorite: haute\n---\n# Site 2027\n"
    )


WITH_CHECKLISTS = FILE + """
#### Liste à cocher : Préparation
- [x] Lire le brief
- [ ] Chiffrer

#### Liste à cocher : Envoi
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
- 2026-11-02 10:12 · Relancé par téléphone
  Rappeler jeudi
- 2026-11-02 11:00 · Devis envoyé
"""

COMMENTS = (Comment("2026-11-02 10:12", "Relancé par téléphone\nRappeler jeudi"), Comment("2026-11-02 11:00", "Devis envoyé"))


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


def test_a_comment_with_a_blank_line_round_trips():
    from dataclasses import replace

    action = replace(ACTION, comments=(Comment("2026-11-02 10:12", "Premier paragraphe\n\nSecond paragraphe"),))
    assert read_action(action_file("", action)) == action


def test_the_rank_of_an_action_is_a_property_written_in_place_and_removed_without_rank():
    from dataclasses import replace

    ranked = action_file(FILE, replace(ACTION, rank=2))
    assert "rang: '2'\n" in ranked or "rang: 2\n" in ranked
    assert read_action(ranked).rank == 2
    assert "rang" not in action_file(ranked, replace(ACTION, rank=None))


def test_a_checklist_written_after_the_comments_is_still_a_checklist():
    file = FILE + """
#### Commentaires
- 2026-11-02 10:12 · Relancé

#### Checklist : Après
- [ ] Rappeler
"""
    action = read_action(file)
    assert [c.name for c in action.checklists] == ["Après"]
    assert [c.text for c in action.comments] == ["Relancé"]
    assert read_action(action_file("", action)) == action  # écrite puis relue : rien ne se perd


CRM_FILE = "---\ntype: crm\n---\n# Clients\n\nIntro.\n"


def test_the_steps_of_a_crm_default_to_progress_and_waiting_for_until_it_chooses_its_own():
    from wiki.domain.crm import DEFAULT_STEPS
    from wiki.infrastructure.markdown_fs.crm_format import read_steps

    assert read_steps(CRM_FILE) == DEFAULT_STEPS


def test_the_steps_are_written_in_the_header_in_order_and_the_rest_of_the_page_is_kept():
    from wiki.infrastructure.markdown_fs.crm_format import read_steps, steps_file

    file = steps_file(CRM_FILE, ("À chiffrer", "Devis envoyé"))

    assert "etapes: [À chiffrer, Devis envoyé]\n" in file
    assert file.endswith("---\n# Clients\n\nIntro.\n") and "type: crm" in file
    assert read_steps(file) == ("À chiffrer", "Devis envoyé")


def test_a_crm_can_choose_to_have_no_step_at_all():
    from wiki.infrastructure.markdown_fs.crm_format import read_steps, steps_file

    assert read_steps(steps_file(CRM_FILE, ())) == ()


# --- Les listes de l'en-tête : tags et étapes sont des listes YAML ---


def test_the_tags_of_an_action_are_written_as_a_yaml_list_and_read_from_a_list():
    from dataclasses import replace

    tagged = action_file(FILE, replace(ACTION, tags=("urgent", "salon d'hiver")))

    assert "tags: [urgent, salon d'hiver]\n" in tagged
    assert read_action(tagged).tags == ("urgent", "salon d'hiver")
    assert "tags" not in action_file(tagged, ACTION)  # sans tag, pas de propriété


def test_the_tags_written_as_a_text_by_an_older_version_are_still_read():
    assert read_action(FILE.replace("statut:", "tags: urgent, salon\nstatut:")).tags == ("urgent", "salon")


def test_the_steps_of_a_crm_are_read_from_a_list_an_empty_list_or_a_text_and_default_when_absent():
    from wiki.domain.crm import DEFAULT_STEPS
    from wiki.infrastructure.markdown_fs.crm_format import read_steps, steps_file

    assert read_steps("---\ntype: crm\netapes: [A, B]\n---\n# C\n") == ("A", "B")
    assert read_steps("---\ntype: crm\netapes: []\n---\n# C\n") == ()
    assert read_steps("---\ntype: crm\netapes: A, B\n---\n# C\n") == ("A", "B")  # l'écriture d'avant : une chaîne à virgules
    assert read_steps("---\ntype: crm\n---\n# C\n") == DEFAULT_STEPS
    assert "etapes: []\n" in steps_file(CRM_FILE, ())


# --- Un geste ne change que le champ touché, octet pour octet ---

HAND_WRITTEN = """---
type: crm-action
aliases: [devis]
statut:   TODO
date: 2026-10-20
canal: e-mail
tags: urgent,salon
---
# Demande de devis

Pour 3 postes.
"""


def test_a_gesture_changes_only_the_field_touched_and_leaves_every_other_byte_as_written():
    from dataclasses import replace

    action = read_action(HAND_WRITTEN)

    changed = action_file(HAND_WRITTEN, replace(action, status="Done"))

    assert changed == HAND_WRITTEN.replace("statut:   TODO", "statut: Done")


def test_an_action_written_again_without_change_is_the_same_file():
    assert action_file(HAND_WRITTEN, read_action(HAND_WRITTEN)) == HAND_WRITTEN


def test_an_action_without_channel_has_no_channel_line():
    from dataclasses import replace

    assert "canal" not in action_file("", replace(ACTION, channel=""))


def test_a_checklist_written_by_an_older_version_is_still_read_and_written_as_a_list_to_tick():
    from dataclasses import replace

    old = WITH_CHECKLISTS.replace("#### Liste à cocher :", "#### Checklist :")

    assert read_action(old).checklists == CHECKLISTS
    assert action_file(old, replace(read_action(old), checklists=CHECKLISTS[:1])).count("#### Liste à cocher : Préparation") == 1


def test_the_persons_of_an_action_are_one_list_with_the_company_of_the_moment():
    from dataclasses import replace

    two = replace(ACTION, persons=(ActionPerson("jean-dupont", "acme"), ActionPerson("marie-durand")))

    written = action_file(FILE, two)

    assert "personnes: ['[[jean-dupont]] · [[acme]]', '[[marie-durand]]']\n" in written
    assert read_action(written).persons == two.persons
    assert "personnes" not in action_file(written, replace(ACTION, persons=()))


def test_an_action_written_by_an_older_version_with_one_person_and_a_company_is_read_and_rewritten_with_persons():
    old = LEGACY_FILE.replace("entreprise: NODATA", "entreprise: acme")

    assert read_action(old).persons == (ActionPerson("jean-dupont", "acme"),)
    written = action_file(old, read_action(old))
    assert "personnes: ['[[jean-dupont]] · [[acme]]']\n" in written
    assert "personne:" not in written
    assert "sens: IN\nauteur: marie\nentreprise: acme\n" in written  # gardés tels quels, sans effet
