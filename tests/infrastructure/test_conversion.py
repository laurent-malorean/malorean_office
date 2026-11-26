"""La conversion à l'ancien format des CRM et des cartes mentales vers le nouveau : une transformation de texte par fichier,
idempotente, qui ne touche que ce qui change. Le dossier d'exemple commun (tests/fixtures/crm-iso) est le format cible : une fiche
de cet exemple, remise à l'ancien format, doit revenir exactement à l'exemple."""

import re
from pathlib import Path

import pytest
import yaml

from wiki.infrastructure.conversion import convert_text, plan_conversion

FIXTURE = Path(__file__).parents[1] / "fixtures" / "crm-iso"


def old_format(text: str) -> str:
    """Une fiche du dossier d'exemple (une action à une personne au plus) écrite comme l'ancienne version la faisait."""
    header, _, body = text.removeprefix("---\n").partition("\n---\n")
    title, _, rest = body.partition("\n")
    props = dict(line.split(": ", 1) if ": " in line else (line.rstrip(":"), "") for line in header.split("\n"))
    if "tags" in props:
        props["tags"] = props["tags"].removeprefix("[").removesuffix("]")
    lines = [f"title: {yaml.safe_dump([title.removeprefix('# ')], allow_unicode=True, width=999).strip()[2:]}", f"type: {props.pop('type')}"]
    if lines[1] == "type: crm-action":
        persons = re.findall(r"\[\[([^\]]+)\]\](?: · \[\[([^\]]+)\]\])?", props.pop("personnes", ""))
        person, company = persons[0] if persons else ("", "")
        lines.append(f"personne: '[[{person}]]'" if person else "personne:")
        lines += ["sens: OUT", f"statut: {props.pop('statut')}", f"date: {props.pop('date')}", f"canal: {props.pop('canal', '')}".rstrip()]
        lines += ["auteur: lde", f"entreprise: {company or 'NODATA'}"]
    lines += [f"{name}: {value}" for name, value in props.items()]
    body = rest.removeprefix("\n").replace("#### Liste à cocher :", "#### Checklist :")
    body = re.sub(r"^- (\d{4}-\d\d-\d\d \d\d:\d\d) · ", r"- **lde** · \1 · ", body, flags=re.MULTILINE)
    return "---\n" + "\n".join(lines) + "\n---\n" + body


KEPT = ("sens: OUT", "auteur: lde")


def without_kept(text: str) -> str:
    """Le fichier converti sans les anciennes propriétés gardées, sans effet (sens, auteur, entreprise de l'action)."""
    return "\n".join(l for l in text.split("\n") if not l.startswith(("sens:", "auteur:", "entreprise:")))


def single_person_actions():
    paths = sorted((FIXTURE / "clients" / "actions").glob("*.md"))
    return [p for p in paths if len(re.findall(r"\[\[", re.search(r"^personnes:.*$", p.read_text(encoding="utf-8"), re.MULTILINE).group(0)) if re.search(r"^personnes:", p.read_text(encoding="utf-8"), re.MULTILINE) else []) <= 2]


def test_an_old_action_is_converted_to_the_action_of_the_common_example():
    path = FIXTURE / "clients" / "actions" / "2026-11-26-relance-du-devis-acme.md"
    target = path.read_text(encoding="utf-8")
    legacy = old_format(target)
    assert "title: Relance du devis Acme" in legacy and "personne: '[[sophie-martin]]'" in legacy and "**lde**" in legacy

    converted, changes = convert_text(legacy)

    assert without_kept(converted) == target  # la conversion ne diffère de l'exemple que par les anciennes propriétés gardées
    assert all(line in converted.split("\n") for line in (*KEPT, "entreprise: acme-industries"))
    assert changes
    assert convert_text(converted) == (converted, [])


@pytest.mark.parametrize("path", single_person_actions(), ids=lambda p: p.name)
def test_every_single_person_action_of_the_common_example_comes_back_to_the_example(path):
    target = path.read_text(encoding="utf-8")

    assert without_kept(convert_text(old_format(target))[0]) == target


def test_the_files_of_the_common_example_are_already_converted():
    for path in sorted(FIXTURE.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        assert convert_text(text) == (text, []), path.name


def test_a_fiche_gets_its_title_as_heading_and_its_tags_as_a_list_and_keeps_the_rest_byte_for_byte():
    old = "---\ntitle: Acme\ntype: crm-entreprise\ntags: client, historique\naliases:   [a]\nsite: https://acme.fr\n---\nNotes libres.\n"

    new, changes = convert_text(old)

    assert new == "---\ntype: crm-entreprise\ntags: [client, historique]\naliases:   [a]\nsite: https://acme.fr\n---\n# Acme\n\nNotes libres.\n"
    assert changes == ["titre `title:` → titre `#`", "tags en liste"]
    assert convert_text(new) == (new, [])  # idempotente


def test_the_steps_of_a_crm_written_as_a_text_become_a_list():
    new, changes = convert_text("---\ntitle: Clients\ntype: crm\netapes: À chiffrer, Devis envoyé\n---\n")

    assert new == "---\ntype: crm\netapes: [À chiffrer, Devis envoyé]\n---\n# Clients\n"
    assert "étapes en liste" in changes


def test_a_mind_map_gets_its_heading_after_the_header_and_cyan_becomes_turquoise():
    old = "---\ntitle: Lancement\ntype: mindmapping\nracines: [{x: 0, y: 0}]\n---\n- Objectifs <!-- couleur: cyan -->\n  - Un\n"

    new, changes = convert_text(old)

    assert new == "---\ntitle: Lancement\ntype: mindmapping\nracines: [{x: 0, y: 0}]\n---\n# Lancement\n- Objectifs <!-- couleur: turquoise -->\n  - Un\n"
    assert len(changes) == 2
    assert convert_text(new) == (new, [])


def test_an_ordinary_page_is_never_touched():
    page = "---\ntitle: Notes\ntags: a, b\n---\n#### Checklist : x\n- **lde** · 2026-11-01 10:00 · ok\n"

    assert convert_text(page) == (page, [])


def test_an_action_without_person_loses_its_empty_person_line_and_keeps_the_old_properties():
    old = "---\ntitle: Idée\ntype: crm-action\npersonne:\nsens: OUT\nstatut: TODO\ndate: '2026-11-02'\ncanal:\nauteur: lde\nentreprise: NODATA\n---\n"

    assert convert_text(old)[0] == (
        "---\ntype: crm-action\nsens: OUT\nstatut: TODO\ndate: '2026-11-02'\nauteur: lde\nentreprise: NODATA\n---\n# Idée\n")


def test_an_unreadable_action_is_left_alone_and_listed(tmp_path):
    wiki = tmp_path / "wiki"
    wiki.mkdir()
    (wiki / "bonne.md").write_text("---\ntitle: Bonne\ntype: crm-projet\n---\n", encoding="utf-8")
    bad = "---\ntitle: Mauvaise\ntype: crm-action\nstatut: TODO\ndate: hier\n---\n"
    (wiki / "mauvaise.md").write_text(bad, encoding="utf-8")
    (wiki / "binaire.md").write_bytes(b"\xff\xfe\x00")

    plan = plan_conversion(wiki)

    assert [c.path for c in plan.converted] == ["bonne.md"]
    assert sorted(path for path, _ in plan.unreadable) == ["binaire.md", "mauvaise.md"]
    assert (wiki / "mauvaise.md").read_text(encoding="utf-8") == bad
