"""La commande « wiki-convertir » : un workspace d'essai à l'ancien format (un CRM avec ses dossiers-pages, des fiches, des actions
à une personne, des commentaires signés, une carte mentale, une page ordinaire) est converti, puis relu par le wiki : mêmes actions,
mêmes personnes, mêmes commentaires, mêmes tags qu'avant. À blanc par défaut ; idempotente ; refuse si le serveur écrit."""

import hashlib
import os
import subprocess

import pytest

from wiki.application.crm import OpenCompany, OpenCrm, OpenPerson
from wiki.convert_cli import main
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

OLD = {
    "accueil.md": "---\ntitle: Accueil\n---\nBienvenue.\n",
    "accueil/notes.md": "---\ntitle: Notes\ntags: a, b\n---\n#### Checklist : ordinaire\n- **lde** · 2026-11-01 10:00 · pas un CRM\n",
    "accueil/carte.md": "---\ntitle: Carte\ntype: mindmapping\nracines: [{x: 0, y: 0}]\n---\n- Idée <!-- couleur: cyan -->\n  - Sous-idée\n",
    "accueil/clients.md": "---\ntitle: Mon CRM\ntype: crm\netapes: [Progress, WaitingFor]\n---\n",
    "accueil/clients/personnes.md": "---\ntitle: Personnes\ntype: crm-dossier\n---\n",
    "accueil/clients/entreprises.md": "---\ntitle: Entreprises\ntype: crm-dossier\n---\n",
    "accueil/clients/actions.md": "---\ntitle: Actions\ntype: crm-dossier\n---\n",
    "accueil/clients/projets.md": "---\ntitle: Projets\ntype: crm-dossier\n---\n",
    "accueil/clients/entreprises/acme.md": "---\ntitle: Acme\ntype: crm-entreprise\nsecteur: Industrie\n---\nNotes **libres**.\n",
    "accueil/clients/personnes/jean-dupont.md": (
        "---\ntitle: Jean Dupont\ntype: crm-personne\nentreprise: '[[acme]]'\nparcours: ['[[acme]] · 2026-10-26 →']\nfonction: Achats\n---\n"),
    "accueil/clients/personnes/marie.md": "---\ntitle: Marie\ntype: crm-personne\n---\n",
    "accueil/clients/projets/site.md": "---\ntitle: Site\ntype: crm-projet\ncouleur: bleu\n---\n",
    "accueil/clients/actions/2026-10-26-devis.md": (
        "---\ntitle: Devis\ntype: crm-action\npersonne: '[[jean-dupont]]'\nsens: IN\nstatut: Progress\ndate: '2026-10-26'\ncanal: e-mail\n"
        "auteur: lde\nentreprise: acme\nprojet: '[[site]]'\ncouleur: bleu\ntags: Urgent, Salon\nrang: 1\n---\n"
        "Pour 3 postes.\n\n#### Checklist : Préparation\n- [x] Lire\n- [ ] Chiffrer\n\n"
        "#### Commentaires\n- **lde** · 2026-10-26 10:12 · Relancé\n  Rappeler jeudi\n- **clé chatgpt** · 2026-10-27 09:00 · Envoyé\n"),
    "accueil/clients/actions/2026-10-27-idee.md": (
        "---\ntitle: Idée en l'air\ntype: crm-action\npersonne:\nsens: OUT\nstatut: TODO\ndate: '2026-10-27'\ncanal:\nauteur: lde\nentreprise: NODATA\n---\n"),
    "accueil/clients/actions/2026-10-28-marie.md": (
        "---\ntitle: Appeler Marie\ntype: crm-action\npersonne: '[[marie]]'\nsens: OUT\nstatut: Done\ndate: '2026-10-28'\ncanal:\nauteur: lde\nentreprise: NODATA\n---\n"),
}


@pytest.fixture
def root(tmp_path):
    for relative, text in OLD.items():
        path = tmp_path / "ws" / "wiki" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        os.utime(path, (1_700_000_000, 1_700_000_000))  # anciens : le serveur n'y écrit pas
    return tmp_path


def snapshot(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((root / "ws").rglob("*")) if p.is_file() and ".git" not in p.parts}


def read_crm(root):
    """Ce que le wiki lit du CRM : ses actions (statut, date, personnes, tags, texte, listes, commentaires), ses personnes."""
    repo = FileSystemWorkspaceRepository(root)
    crm = PageId.parse("accueil/clients")
    view = OpenCrm(repo)("ws", crm)
    actions = sorted((a.action.title, a.action.status, a.action.date, a.action.channel, a.action.project, a.action.tags, a.action.description,
                      [(p.page.title, p.company) for p in a.persons], a.action.checklists, a.action.comments, a.action.rank) for a in view.actions)
    people = sorted((p.page.title, p.company, p.function, p.open_actions) for p in view.people)
    jean = OpenPerson(repo)("ws", PageId.parse("accueil/clients/personnes/jean-dupont"))
    acme = OpenCompany(repo)("ws", PageId.parse("accueil/clients/entreprises/acme"))
    return actions, people, view.statuses, [c.title for c in view.companies], jean.career, acme.notes, view.page.title


def run(root, capsys, *args):
    code = main(["ws", *args], root=root)
    return code, capsys.readouterr().out


def test_the_default_run_changes_nothing_and_lists_what_it_would_change(root, capsys):
    before = snapshot(root)

    code, out = run(root, capsys)

    assert code == 0 and snapshot(root) == before
    assert "9 fichier(s) à convertir" in out and "Essai à blanc : rien n'a été modifié" in out
    assert "action" in out and "carte mentale" in out and "titre `title:` → titre `#`" in out
    assert "-personne: '[[jean-dupont]]'" in out and "+personnes: ['[[jean-dupont]] · [[acme]]']" in out  # un exemple du changement


def test_applying_converts_every_fiche_and_the_wiki_reads_the_same_data_as_before(root, capsys):
    before = read_crm(root)

    code, out = run(root, capsys, "--appliquer")

    assert code == 0 and "9 fichier(s) converti(s)" in out
    assert read_crm(root) == before
    action = (root / "ws/wiki/accueil/clients/actions/2026-10-26-devis.md").read_text(encoding="utf-8")
    assert action == (
        "---\ntype: crm-action\npersonnes: ['[[jean-dupont]] · [[acme]]']\nsens: IN\nstatut: Progress\ndate: '2026-10-26'\ncanal: e-mail\n"
        "auteur: lde\nentreprise: acme\nprojet: '[[site]]'\ncouleur: bleu\ntags: [Urgent, Salon]\nrang: 1\n---\n# Devis\n\nPour 3 postes.\n\n"
        "#### Liste à cocher : Préparation\n- [x] Lire\n- [ ] Chiffrer\n\n"
        "#### Commentaires\n- 2026-10-26 10:12 · Relancé\n  Rappeler jeudi\n- 2026-10-27 09:00 · Envoyé\n")
    assert (root / "ws/wiki/accueil/clients/actions/2026-10-27-idee.md").read_text(encoding="utf-8") == (
        "---\ntype: crm-action\nsens: OUT\nstatut: TODO\ndate: '2026-10-27'\nauteur: lde\nentreprise: NODATA\n---\n# Idée en l'air\n")
    assert (root / "ws/wiki/accueil/carte.md").read_text(encoding="utf-8").count("turquoise") == 1
    assert (root / "ws/wiki/accueil/carte.md").read_text(encoding="utf-8").startswith("---\ntitle: Carte\ntype: mindmapping")


def test_pages_that_are_not_cards_nor_mind_maps_and_the_folder_pages_are_left_as_they_are(root, capsys):
    run(root, capsys, "--appliquer")

    for relative in ("accueil.md", "accueil/notes.md", "accueil/clients/personnes.md", "accueil/clients/actions.md"):
        assert (root / "ws/wiki" / relative).read_text(encoding="utf-8") == OLD[relative]


def test_the_conversion_is_one_version_of_the_history_and_the_state_before_is_kept(root, capsys):
    run(root, capsys, "--appliquer")

    log = subprocess.run(["git", "-C", str(root / "ws/wiki"), "log", "--format=%an|%s"], capture_output=True, text=True, check=True).stdout.split("\n")
    assert [line for line in log if line] == [
        "conversion|Conversion au format commun des CRM et des cartes mentales", "conversion|Avant la conversion"]
    changed = subprocess.run(["git", "-C", str(root / "ws/wiki"), "diff", "--stat", "HEAD~1", "HEAD"], capture_output=True, text=True, check=True).stdout
    assert "actions/2026-10-26-devis.md" in changed and "accueil/notes.md" not in changed


def test_running_it_again_changes_nothing_and_says_so(root, capsys):
    run(root, capsys, "--appliquer")
    after = snapshot(root)

    code, out = run(root, capsys, "--appliquer")

    assert code == 0 and snapshot(root) == after
    assert "Rien à convertir" in out
    log = subprocess.run(["git", "-C", str(root / "ws/wiki"), "log", "--format=%s"], capture_output=True, text=True, check=True).stdout
    assert len(log.split("\n")) - 1 == 2  # pas de nouvelle version


def test_it_refuses_when_the_server_seems_to_be_writing(root, capsys):
    (root / "ws/wiki/accueil/.clients.md.tmp").write_text("en cours", encoding="utf-8")
    before = snapshot(root)

    code, out = run(root, capsys, "--appliquer")

    assert code == 1 and "Refusé" in out and "écriture est en cours" in out
    assert snapshot(root) == before


def test_it_refuses_when_a_file_was_just_modified(root, capsys):
    os.utime(root / "ws/wiki/accueil/notes.md")  # modifié à l'instant

    code, out = run(root, capsys, "--appliquer")

    assert code == 1 and "moins de 30 secondes" in out


def test_a_workspace_that_does_not_exist_is_refused(root, capsys):
    assert main(["inconnu"], root=root) == 1
    assert "n'existe pas" in capsys.readouterr().out


def test_an_unreadable_fiche_is_left_as_it_is_and_listed_at_the_end(root, capsys):
    bad = root / "ws/wiki/accueil/clients/actions/cassee.md"
    bad.write_text("---\ntitle: Cassée\ntype: crm-action\nstatut: TODO\ndate: hier\n---\n", encoding="utf-8")
    os.utime(bad, (1_700_000_000, 1_700_000_000))

    code, out = run(root, capsys, "--appliquer")

    assert code == 0 and "1 fichier(s) laissé(s) tel(s) quel(s)" in out and "cassee.md" in out
    assert bad.read_text(encoding="utf-8").startswith("---\ntitle: Cassée")
