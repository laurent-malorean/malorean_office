"""Conformité au format commun (docs/format-crm.md § 10) : le dossier d'exemple commun, partagé avec MALOREAN_NOTES, est chargé,
puis chaque fiche est réécrite sans changement : le fichier reste identique octet pour octet. Puis un geste qui change un seul
champ ne change que ce champ."""

import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from wiki.application.crm import OpenCompany, OpenCrm, OpenPerson
from wiki.domain.crm import ACTION_TYPE, CRM_TYPE, PERSON_TYPE, PROJECT_TYPE, ActionPerson
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.crm_format import (
    action_file, career_file, project_file, read_action, read_career, read_project, read_steps, steps_file,
)
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

FIXTURE = Path(__file__).parents[1] / "fixtures" / "crm-iso"
FILES = sorted(p for p in FIXTURE.rglob("*.md"))


def rewritten(text: str) -> str:
    """Le fichier lu par le wiki puis réécrit tel quel."""
    kind = split_front_matter(text)[0]["type"]
    if kind == ACTION_TYPE:
        return action_file(text, read_action(text))
    if kind == PERSON_TYPE:
        return career_file(text, read_career(text))
    if kind == PROJECT_TYPE:
        return project_file(text, read_project(text))
    if kind == CRM_TYPE:
        return steps_file(text, read_steps(text))
    return text  # une entreprise : ses champs et ses notes ne sont écrits que par ses gestes


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.relative_to(FIXTURE).as_posix())
def test_a_fiche_of_the_common_example_is_written_again_byte_for_byte(path):
    text = path.read_text(encoding="utf-8")

    assert rewritten(text) == text


def test_a_gesture_changes_only_the_field_it_touches():
    path = FIXTURE / "clients" / "actions" / "2026-11-26-idee-de-newsletter.md"
    text = path.read_text(encoding="utf-8")

    changed = action_file(text, replace(read_action(text), status="Done", rank=None))

    assert changed == text.replace("statut: TODO", "statut: Done").replace("rang: 1\n", "")  # le rang s'efface avec le statut


def test_giving_a_person_to_an_action_changes_only_its_persons_line():
    path = FIXTURE / "clients" / "actions" / "2026-11-26-idee-de-newsletter.md"
    text = path.read_text(encoding="utf-8")
    action = read_action(text)

    changed = action_file(text, replace(action, persons=(ActionPerson("jean-dupont", "acme"),)))

    assert changed.replace("personnes: ['[[jean-dupont]] · [[acme]]']\n", "") == text  # la ligne est ajoutée, rien d'autre ne bouge
    assert changed.startswith("---\ntype: crm-action\n")


def test_the_wiki_loads_the_common_example_as_a_crm(tmp_path):
    wiki = tmp_path / "ws" / "wiki"
    (wiki / "ws").mkdir(parents=True)
    (wiki / "ws.md").write_text("---\ntitle: Ws\n---\n", encoding="utf-8")
    shutil.copy(FIXTURE / "clients.md", wiki / "ws" / "clients.md")
    shutil.copytree(FIXTURE / "clients", wiki / "ws" / "clients")
    repo = FileSystemWorkspaceRepository(tmp_path)

    view = OpenCrm(repo)("ws", PageId.parse("ws/clients"))

    assert view.page.title == "Clients"
    assert len(view.actions) == 18 and len(view.people) == 16 and len(view.companies) == 4 and len(view.projects) == 4
    assert view.statuses == ("TODO", "Progress", "WaitingFor", "Done", "Cancel")
    newsletter = next(a for a in view.actions if a.action.title == "Idée de newsletter")
    assert newsletter.persons == () and newsletter.action.rank == 1 and len(newsletter.action.comments) == 2
    two_companies = next(a for a in view.actions if a.action.title == "Revue trimestrielle des comptes clés")
    assert {p.company for p in two_companies.persons} == {"Acme Industries", "Nordik Logistique", "Pharmalab France", "Gourmet Bistro Group"}
    alice = OpenPerson(repo)("ws", PageId.parse("ws/clients/personnes/alice-sans-entreprise"))
    assert (alice.company, [s.company for s in alice.career]) == ("NODATA", ["Acme Industries"])
    acme = OpenCompany(repo)("ws", PageId.parse("ws/clients/entreprises/acme-industries"))
    assert acme.page.title == "Acme Industries" and "Client historique" in acme.notes
