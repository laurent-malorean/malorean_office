import os
import time
from pathlib import Path

import pytest

from wiki.application.ports import InvalidWorkspace, PageNotFound, WorkspaceNotFound
from wiki.domain.model import PageId, PageLink, PageSummary, Paragraph, Span, Workspace
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository


def write(root: Path, relative: str, content: str = "") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write(tmp_path, "exemple1/wiki/accueil.md", "---\ntitle: Accueil\n---\nBienvenue.")
    write(tmp_path, "exemple1/wiki/accueil/architecture.md", "---\ntitle: Architecture\n---\n")
    write(tmp_path, "exemple1/wiki/accueil/architecture/api.md", "Sans titre.")
    write(tmp_path, "exemple1/wiki/accueil/glossaire-metier.md", "---\ntitle: Glossaire métier\n---\n")
    write(tmp_path, "exemple2/wiki/index.md")
    return tmp_path


@pytest.fixture
def repo(root: Path) -> FileSystemWorkspaceRepository:
    return FileSystemWorkspaceRepository(root)


def test_each_subdirectory_is_a_workspace_whose_main_page_is_its_only_root_file(repo):
    assert repo.list_workspaces() == [
        Workspace("exemple1", PageId.parse("accueil")),
        Workspace("exemple2", PageId.parse("index")),
    ]


def test_invalid_and_hidden_directories_are_not_listed(root, repo):
    write(root, "vide/notes.txt")
    write(root, "double/wiki/a.md")
    write(root, "double/wiki/b.md")
    write(root, ".cache/x.md")

    assert [w.name for w in repo.list_workspaces()] == ["exemple1", "exemple2"]


def test_get_workspace(repo):
    assert repo.get_workspace("exemple1") == Workspace("exemple1", PageId.parse("accueil"))


def test_get_unknown_workspace(repo):
    with pytest.raises(WorkspaceNotFound):
        repo.get_workspace("inconnu")


def test_get_workspace_with_two_main_pages_is_invalid(root, repo):
    write(root, "double/wiki/a.md")
    write(root, "double/wiki/b.md")

    with pytest.raises(InvalidWorkspace):
        repo.get_workspace("double")


def test_read_file_gives_the_whole_file_of_the_page(repo):
    assert repo.read_file("exemple1", PageId.parse("accueil")) == "---\ntitle: Accueil\n---\nBienvenue."

    with pytest.raises(PageNotFound):
        repo.read_file("exemple1", PageId.parse("accueil/absente"))


def test_get_page_reads_title_and_blocks(repo):
    page = repo.get_page("exemple1", PageId.parse("accueil"))

    assert page.title == "Accueil"
    assert page.blocks == (Paragraph((Span("Bienvenue."),)),)


def test_title_falls_back_to_file_name(repo):
    assert repo.get_page("exemple1", PageId.parse("accueil/architecture/api")).title == "api"


def test_get_unknown_page(repo):
    with pytest.raises(PageNotFound):
        repo.get_page("exemple1", PageId.parse("accueil/inconnue"))


def test_page_in_unknown_workspace(repo):
    with pytest.raises(WorkspaceNotFound):
        repo.get_page("inconnu", PageId.parse("accueil"))


def test_children_are_sorted_by_title(repo):
    assert repo.list_children("exemple1", PageId.parse("accueil")) == [
        PageSummary(PageId.parse("accueil/architecture"), "Architecture"),
        PageSummary(PageId.parse("accueil/glossaire-metier"), "Glossaire métier"),
    ]


def test_page_without_children_folder_has_no_children(repo):
    assert repo.list_children("exemple1", PageId.parse("accueil/glossaire-metier")) == []


def test_non_markdown_and_hidden_files_are_not_children(root, repo):
    write(root, "exemple1/wiki/accueil/image.png")
    write(root, "exemple1/wiki/accueil/.brouillon.md")

    assert len(repo.list_children("exemple1", PageId.parse("accueil"))) == 2


def test_children_of_unknown_page(repo):
    with pytest.raises(PageNotFound):
        repo.list_children("exemple1", PageId.parse("accueil/inconnue"))


def test_file_changes_are_visible_without_restart(root, repo):
    write(root, "exemple1/wiki/accueil.md", "---\ntitle: Nouveau titre\n---\n")

    assert repo.get_page("exemple1", PageId.parse("accueil")).title == "Nouveau titre"


def test_page_in_orphan_folder_is_ignored(root, repo):
    write(root, "exemple1/wiki/accueil/sans-parent/orpheline.md")

    with pytest.raises(PageNotFound):
        repo.get_page("exemple1", PageId.parse("accueil/sans-parent/orpheline"))


@pytest.mark.parametrize("name", ["..", ".cache", "a/b", ""])
def test_workspace_name_cannot_escape_the_root(repo, name):
    with pytest.raises(WorkspaceNotFound):
        repo.get_workspace(name)


def test_symlink_escaping_the_root_is_not_served(root, repo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("dehors") / "secret.md"
    outside.write_text("secret", encoding="utf-8")
    (root / "exemple1/wiki/accueil/fuite.md").symlink_to(outside)

    with pytest.raises(PageNotFound):
        repo.get_page("exemple1", PageId.parse("accueil/fuite"))


def test_links_to_pages_are_resolved_from_the_page_location(root, repo):
    write(root, "exemple1/wiki/accueil/architecture.md", "Voir [API](architecture/api.md) et [glossaire](glossaire-metier.md).")

    (paragraph,) = repo.get_page("exemple1", PageId.parse("accueil/architecture")).blocks

    assert [s.link for s in paragraph.spans if s.link] == [
        PageLink(PageId.parse("accueil/architecture/api")),
        PageLink(PageId.parse("accueil/glossaire-metier")),
    ]


def test_page_exists(repo):
    assert repo.page_exists("exemple1", PageId.parse("accueil/architecture/api"))
    assert not repo.page_exists("exemple1", PageId.parse("accueil/absente"))
    assert not repo.page_exists("inconnu", PageId.parse("accueil"))


def test_a_page_is_read_again_only_once_its_file_has_changed(root, repo, monkeypatch):
    reads = []
    read_bytes, read_text = Path.read_bytes, Path.read_text
    monkeypatch.setattr(Path, "read_bytes", lambda self: reads.append(self.name) or read_bytes(self))
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: reads.append(self.name) or read_text(self, *a, **k))
    accueil = PageId.parse("accueil")
    old = time.time() - 60
    for page in root.rglob("*.md"):
        os.utime(page, (old, old))  # modifiées il y a longtemps

    for _ in range(3):
        repo.get_page("exemple1", accueil)
        repo.list_children("exemple1", accueil)
    assert sorted(reads) == ["accueil.md", "architecture.md", "glossaire-metier.md"]

    write(root, "exemple1/wiki/accueil.md", "---\ntitle: Accueil\n---\nModifiée.")
    assert repo.get_page("exemple1", accueil).blocks == (Paragraph((Span("Modifiée."),)),)


def test_a_page_changed_just_now_is_always_read_again(repo, monkeypatch):
    """Une modification rapprochée peut garder date, taille et inode : jamais de contenu ni de version périmés."""
    reads = []
    read_bytes = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda self: reads.append(self.name) or read_bytes(self))

    for _ in range(3):
        repo.get_page("exemple1", PageId.parse("accueil"))

    assert reads == ["accueil.md"] * 3


def test_markdown_of_a_page_already_read_is_not_read_again(root, repo, monkeypatch):
    old = time.time() - 60
    for page in root.rglob("*.md"):
        os.utime(page, (old, old))
    reads = []
    read_bytes = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda self: reads.append(self.name) or read_bytes(self))
    accueil = PageId.parse("accueil")

    page = repo.get_page("exemple1", accueil)
    source = repo.read_source("exemple1", accueil)

    assert reads == ["accueil.md"]
    assert (source.markdown, source.version) == ("Bienvenue.", page.version)


def test_listing_children_reads_only_their_titles(root, repo, monkeypatch):
    from wiki.infrastructure.markdown_fs import files as repository  # là où les pages sont lues

    parsed = []
    parse = repository.parse_document
    monkeypatch.setattr(repository, "parse_document", lambda *a, **k: parsed.append(1) or parse(*a, **k))

    children = repo.list_children("exemple1", PageId.parse("accueil"))

    assert [c.title for c in children] == ["Architecture", "Glossaire métier"]
    assert parsed == []


def test_only_the_pages_opened_most_recently_stay_in_memory(root, monkeypatch):
    """Une page analysée pèse bien plus que son fichier : seules les dernières ouvertes sont gardées."""
    from wiki.infrastructure.markdown_fs import files as repository  # là où les pages sont lues

    monkeypatch.setattr(repository, "_MAX_OPEN_PAGES", 2)
    repo = FileSystemWorkspaceRepository(root)
    old = time.time() - 60
    for page in root.rglob("*.md"):
        os.utime(page, (old, old))
    reads = []
    read_bytes = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda self: reads.append(self.name) or read_bytes(self))

    for page_id in ("accueil", "accueil/architecture", "accueil/glossaire-metier", "accueil/glossaire-metier", "accueil"):
        repo.get_page("exemple1", PageId.parse(page_id))

    assert reads == ["accueil.md", "architecture.md", "glossaire-metier.md", "accueil.md"]


def test_page_titles_lists_every_page_in_order_without_parsing_them(root, repo, monkeypatch, tmp_path_factory):
    """Choisir une page par son titre : seuls les titres sont lus, dans l'en-tête de chaque fichier, sans mémoire."""
    write(root, "exemple1/wiki/accueil/sans-parent/orpheline.md")
    write(root, "exemple1/wiki/accueil/.cachee.md")
    outside = tmp_path_factory.mktemp("dehors") / "secret.md"
    outside.write_text("secret", encoding="utf-8")
    (root / "exemple1/wiki/accueil/fuite.md").symlink_to(outside)
    parsed = count_parsing(monkeypatch)

    titles = repo.page_titles("exemple1")

    assert [(str(p.id), p.title) for p in titles] == [
        ("accueil", "Accueil"),
        ("accueil/architecture", "Architecture"),
        ("accueil/architecture/api", "api"),
        ("accueil/glossaire-metier", "Glossaire métier"),
    ]
    assert parsed == []


def test_a_title_changed_outside_the_wiki_is_seen_at_once(root, repo):
    repo.page_titles("exemple1")
    write(root, "exemple1/wiki/accueil/architecture.md", "---\ntitle: Archi\n---\n")

    assert "Archi" in [p.title for p in repo.page_titles("exemple1")]


def test_the_links_of_each_page_and_the_pages_linking_to_a_page(root, repo):
    write(root, "exemple1/wiki/accueil.md", "---\ntitle: Accueil\n---\n[G](accueil/glossaire-metier.md) puis [A](accueil/architecture.md)")
    write(root, "exemple1/wiki/accueil/architecture.md", "---\ntitle: Architecture\n---\n[G](glossaire-metier.md)")

    assert repo.links_of("exemple1")[PageId.parse("accueil")] == (
        PageId.parse("accueil/glossaire-metier"), PageId.parse("accueil/architecture"),
    )
    assert repo.linking_to("exemple1", PageId.parse("accueil/glossaire-metier")) == [
        PageSummary(PageId.parse("accueil"), "Accueil"), PageSummary(PageId.parse("accueil/architecture"), "Architecture"),
    ]


def test_the_text_of_each_page_for_the_search(root, repo):
    write(root, "exemple1/wiki/accueil/glossaire-metier.md", "---\ntitle: Glossaire métier\n---\n**Workspace** : un espace.")

    texts = {str(p.page.id): (p.page.title, p.text) for p in repo.page_texts("exemple1")}

    assert texts["accueil/glossaire-metier"] == ("Glossaire métier", "Workspace : un espace.")


def count_parsing(monkeypatch) -> list:
    from wiki.infrastructure.markdown_fs import files as repository  # là où les pages sont lues

    parsed = []
    parse = repository.parse_document
    monkeypatch.setattr(repository, "parse_document", lambda *a, **k: parsed.append(1) or parse(*a, **k))
    return parsed


def age(root):
    old = time.time() - 60
    for page in root.rglob("*.md"):
        os.utime(page, (old, old))
    return old


def test_each_workspace_keeps_its_indexes_in_its_own_folder(root):
    repo = FileSystemWorkspaceRepository(root, keep_indexes=True)
    for workspace in ("exemple1", "exemple2"):
        repo.page_titles(workspace)
        repo.links_of(workspace)
        repo.page_texts(workspace)

    repo.save_indexes()

    for workspace in ("exemple1", "exemple2"):
        assert sorted(p.name for p in (root / workspace / ".index").iterdir()) == ["liens.json", "textes.json", "titres.json"]
    assert sorted(p.name for p in root.iterdir()) == ["exemple1", "exemple2"]  # rien de commun aux workspaces


def test_indexes_are_kept_across_a_restart_and_only_changed_pages_are_read_again(root, monkeypatch):
    """Sur un petit serveur, analyser toutes les pages à chaque lancement prend une minute."""
    old = age(root)
    before = FileSystemWorkspaceRepository(root, keep_indexes=True)
    links, texts = before.links_of("exemple1"), before.page_texts("exemple1")
    before.save_indexes()
    write(root, "exemple1/wiki/accueil/architecture.md", "---\ntitle: Archi\n---\nNouveau.")
    os.utime(root / "exemple1/wiki/accueil/architecture.md", (old + 1, old + 1))
    parsed = count_parsing(monkeypatch)

    after = FileSystemWorkspaceRepository(root, keep_indexes=True)

    assert after.links_of("exemple1") == links
    assert [(p.page.title, p.text) for p in after.page_texts("exemple1")][1] == ("Archi", "Nouveau.")
    assert len(after.page_texts("exemple1")) == len(texts)
    assert parsed == [1]  # la page changée, lue une fois pour ses liens et son texte


@pytest.mark.parametrize("content", [None, "pas du JSON", '{"version": 999}'])
def test_a_missing_or_unreadable_index_file_only_means_reading_the_pages(root, content):
    if content is not None:
        (root / "exemple1/.index").mkdir()
        (root / "exemple1/.index/textes.json").write_text(content, encoding="utf-8")

    texts = FileSystemWorkspaceRepository(root, keep_indexes=True).page_texts("exemple1")

    assert [p.page.title for p in texts] == ["Accueil", "Architecture", "api", "Glossaire métier"]


def test_the_indexes_read_again_only_the_pages_that_changed(root, repo, monkeypatch):
    age(root)
    repo.links_of("exemple1")
    repo.page_texts("exemple1")
    parsed = count_parsing(monkeypatch)

    repo.links_of("exemple1")
    repo.page_texts("exemple1")
    write(root, "exemple1/wiki/accueil/architecture.md", "---\ntitle: Archi\n---\n[G](glossaire-metier.md)")
    linking = repo.linking_to("exemple1", PageId.parse("accueil/glossaire-metier"))

    assert parsed == [1]
    assert linking == [PageSummary(PageId.parse("accueil/architecture"), "Archi")]


def test_has_children_without_reading_them(root, repo, monkeypatch):
    write(root, "exemple1/wiki/accueil/glossaire-metier/.cachee.md")
    write(root, "exemple1/wiki/accueil/glossaire-metier/notes.txt")
    parsed = count_parsing(monkeypatch)

    assert repo.has_children("exemple1", PageId.parse("accueil"))
    assert repo.has_children("exemple1", PageId.parse("accueil/architecture"))
    assert not repo.has_children("exemple1", PageId.parse("accueil/glossaire-metier"))
    assert not repo.has_children("exemple1", PageId.parse("accueil/architecture/api"))
    assert parsed == []


@pytest.mark.parametrize("read", ["page_titles", "links_of", "page_texts"])
def test_the_pages_of_an_unknown_workspace(repo, read):
    with pytest.raises(WorkspaceNotFound):
        getattr(repo, read)("inconnu")


def test_links_written_with_the_page_path_are_fixed_against_the_pages_of_the_workspace(repo):
    result = repo.fix_links(
        "exemple1", PageId.parse("accueil/architecture"),
        "[API](accueil/architecture/api.md), [Glossaire](accueil/glossaire-metier), [X](architecture/x.md)",
    )

    assert result.markdown == "[API](architecture/api.md), [Glossaire](glossaire-metier.md), [X](architecture/x.md)"
    assert result.broken == ("architecture/x.md",)


# --- Rangement : le wiki d'un workspace est dans son dossier wiki/ (le workspace accueillera d'autres outils) ---


def test_the_pages_of_a_workspace_are_in_its_wiki_folder(tmp_path):
    (tmp_path / "doc/wiki/accueil").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")
    (tmp_path / "doc/wiki/accueil/notes.md").write_text("---\ntitle: Notes\n---\n", encoding="utf-8")
    (tmp_path / "doc/autre-outil").mkdir()
    (tmp_path / "doc/autre-outil/x.md").write_text("pas une page", encoding="utf-8")
    (tmp_path / "doc/lisez-moi.md").write_text("pas une page", encoding="utf-8")
    repo = FileSystemWorkspaceRepository(tmp_path)

    assert repo.list_workspaces() == [Workspace("doc", PageId.parse("accueil"))]
    assert [c.title for c in repo.list_children("doc", PageId.parse("accueil"))] == ["Notes"]


def test_a_folder_without_wiki_folder_is_not_a_workspace(tmp_path):
    (tmp_path / "ancien").mkdir()
    (tmp_path / "ancien/accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")
    repo = FileSystemWorkspaceRepository(tmp_path)

    assert repo.list_workspaces() == []
    with pytest.raises(WorkspaceNotFound):
        repo.get_workspace("ancien")


def test_a_new_workspace_gets_its_wiki_folder(tmp_path):
    repo = FileSystemWorkspaceRepository(tmp_path)

    repo.create_workspace("projet", "Projet")

    assert (tmp_path / "projet/wiki/projet.md").is_file()
    assert repo.get_workspace("projet") == Workspace("projet", PageId.parse("projet"))


def test_a_page_has_branches_when_one_of_its_sub_pages_has_sub_pages(root, repo):
    write(root, "exemple1/wiki/accueil/architecture/api/routes.md", "Routes.")
    write(root, "exemple1/wiki/accueil/architecture/vide/oublie.md", "Dossier sans sa page : pas une sous-page.")

    assert repo.has_branches("exemple1", PageId.parse("accueil"))  # Architecture a ses sous-pages
    assert repo.has_branches("exemple1", PageId.parse("accueil/architecture"))  # API a ses sous-pages
    assert not repo.has_branches("exemple1", PageId.parse("accueil/architecture/api"))  # Routes n'en a pas
    assert not repo.has_branches("exemple1", PageId.parse("accueil/glossaire-metier"))


def test_a_title_is_read_again_only_when_its_file_changed(root, repo, monkeypatch):
    """Sur un Raspberry Pi, relire le titre de chaque fichier à chaque frappe prend plusieurs secondes."""
    from wiki.infrastructure.markdown_fs import indexes

    age(root)
    repo.page_titles("exemple1")
    reads = []
    head_title = indexes._head_title
    monkeypatch.setattr(indexes, "_head_title", lambda path: reads.append(path.name) or head_title(path))

    repo.page_titles("exemple1")
    write(root, "exemple1/wiki/accueil/architecture.md", "---\ntitle: Archi\n---\n")
    titles = [p.title for p in repo.page_titles("exemple1")]

    assert reads == ["architecture.md"]
    assert "Archi" in titles


def test_the_text_index_keeps_the_texts_ready_for_the_search(root, repo):
    """Minuscules et accents retirés une fois, à l'indexation : une recherche ne replie que ses propres mots."""
    write(root, "exemple1/wiki/accueil/glossaire-metier.md", "---\ntitle: Glossaire Métier\n---\nÉté **Brûlant**.")

    text = next(p for p in repo.page_texts("exemple1") if str(p.page.id) == "accueil/glossaire-metier")

    assert (text.folded_title, text.folded_text) == ("glossaire metier", "ete brulant.")
