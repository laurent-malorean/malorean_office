import io

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.ports import AlreadyExists, PageNotFound, PropertyNotFound, TrashEntryNotFound, VersionConflict, WorkspaceNotFound
from wiki.application.use_cases import (
    CreateChildPage,
    CreatePageAtEnd,
    ReadPage,
    AppendToPage,
    CreateWorkspace,
    GetBacklinks,
    LinkToPage,
    DeletePage,
    ListTrash,
    OpenMindMap,
    PurgeTrash,
    RestorePage,
    EditBlocks,
    FindPages,
    GetPageSource,
    GetPageTree,
    ListWorkspaces,
    OpenPage,
    PageTree,
    RenamePage,
    SavePageSource,
    SearchPages,
    SetProperty,
    RemoveProperty,
    AttachFile,
)
from wiki.domain.editing import DeleteBlock, InsertBlock
from wiki.domain.model import CannotDeleteMainPage, FileLink, InvalidAttachment, InvalidProperty, InvalidTitle, Page, Property, PageId, PageLink, PageSummary, Paragraph, Span


@pytest.fixture
def repo() -> InMemoryWorkspaceRepository:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil", "Bienvenue.")
    repo.add_page("doc", "accueil/architecture", "Architecture")
    repo.add_page("doc", "accueil/architecture/api", "API")
    repo.add_page("doc", "accueil/glossaire", "Glossaire")
    repo.add_page("notes", "index", "Notes")
    return repo


def summary(page_id: str, title: str) -> PageSummary:
    return PageSummary(PageId.parse(page_id), title)


def test_list_workspaces(repo):
    assert [w.name for w in ListWorkspaces(repo)()] == ["doc", "notes"]


def test_open_page_returns_its_content(repo):
    view = OpenPage(repo)("doc", PageId.parse("accueil"))

    assert view.page.title == "Accueil"
    assert len(view.page.blocks) == 1


def test_breadcrumb_goes_from_main_page_to_current_page(repo):
    view = OpenPage(repo)("doc", PageId.parse("accueil/architecture/api"))

    assert view.breadcrumb == (
        summary("accueil", "Accueil"),
        summary("accueil/architecture", "Architecture"),
        summary("accueil/architecture/api", "API"),
    )


def test_open_page_lists_its_children(repo):
    view = OpenPage(repo)("doc", PageId.parse("accueil"))

    assert view.children == (
        summary("accueil/architecture", "Architecture"),
        summary("accueil/glossaire", "Glossaire"),
    )


def test_page_tree_covers_the_whole_workspace(repo):
    tree = GetPageTree(repo)("doc")

    assert tree == PageTree(
        summary("accueil", "Accueil"),
        (
            PageTree(
                summary("accueil/architecture", "Architecture"),
                (PageTree(summary("accueil/architecture/api", "API"), ()),),
                has_children=True,
            ),
            PageTree(summary("accueil/glossaire", "Glossaire"), ()),
        ),
        has_children=True,
    )


def link_to(page_id: str) -> Paragraph:
    return Paragraph((Span(page_id, link=PageLink(PageId.parse(page_id))),))


def test_children_follow_the_order_of_the_links_in_the_parent_page(repo):
    repo.add_page("doc", "accueil/zebre", "Zèbre")
    repo.set_blocks("doc", "accueil", (link_to("accueil/zebre"), link_to("accueil/glossaire")))

    view = OpenPage(repo)("doc", PageId.parse("accueil"))
    tree = GetPageTree(repo)("doc")

    expected = ("Zèbre", "Glossaire", "Architecture")
    assert tuple(c.title for c in view.children) == expected
    assert tuple(c.page.title for c in tree.children) == expected


def test_children_without_link_in_the_page_are_listed_apart(repo):
    repo.set_blocks("doc", "accueil", (link_to("accueil/glossaire"),))

    view = OpenPage(repo)("doc", PageId.parse("accueil"))

    assert view.unlinked_children == (summary("accueil/architecture", "Architecture"),)


def test_page_tree_does_not_open_each_page(repo, monkeypatch):
    """Sur un gros wiki, ouvrir chaque page pour n'en montrer que le titre ralentit tout l'affichage."""
    repo.add_page("doc", "accueil/zebre", "Zèbre")
    repo.set_blocks("doc", "accueil", (link_to("accueil/zebre"),))
    expected = GetPageTree(repo)("doc")
    monkeypatch.setattr(repo, "get_page", lambda *_: pytest.fail("page ouverte"))
    monkeypatch.setattr(repo, "list_children", lambda *_: pytest.fail("enfants listés page par page"))

    assert GetPageTree(repo)("doc") == expected


def test_only_the_open_branches_of_the_tree_are_read(repo, monkeypatch):
    """Sur un gros wiki, seules les pages dépliées montrent leurs sous-pages : le reste n'est pas lu."""
    monkeypatch.setattr(repo, "outline", lambda *_: pytest.fail("tout le wiki parcouru"))

    tree = GetPageTree(repo)("doc", open={PageId.parse("accueil")})

    assert tree == PageTree(
        summary("accueil", "Accueil"),
        (
            PageTree(summary("accueil/architecture", "Architecture"), (), has_children=True),
            PageTree(summary("accueil/glossaire", "Glossaire"), ()),
        ),
        has_children=True,
    )


def test_page_tree_of_unknown_workspace(repo):
    with pytest.raises(WorkspaceNotFound):
        GetPageTree(repo)("inconnu")


def test_open_unknown_page(repo):
    with pytest.raises(PageNotFound):
        OpenPage(repo)("doc", PageId.parse("accueil/inconnue"))


def test_open_page_reports_links_to_missing_pages(repo):
    links = (Span("ok", link=PageLink(PageId.parse("accueil/glossaire"))), Span("ko", link=PageLink(PageId.parse("accueil/absente"))))
    repo.set_blocks("doc", "accueil", (Paragraph(links),))

    view = OpenPage(repo)("doc", PageId.parse("accueil"))

    assert view.missing_pages == frozenset({PageId.parse("accueil/absente")})


def test_search_covers_every_page_of_the_workspace_best_first(repo):
    repo.add_page("doc", "accueil/architecture/api/routes", "Routes", "Les routes de l'API.")

    results = SearchPages(repo)("doc", "api")

    assert [r.page.title for r in results] == ["API", "Routes"]


def test_search_does_not_open_every_page(repo, monkeypatch):
    """Garder en mémoire chaque page ouverte pour une recherche finit par remplir la mémoire."""
    repo.add_page("doc", "accueil/architecture/api/routes", "Routes", "Les routes de l'API.")
    monkeypatch.setattr(repo, "get_page", lambda *_: pytest.fail("page ouverte"))
    monkeypatch.setattr(repo, "list_children", lambda *_: pytest.fail("enfants listés page par page"))

    results = SearchPages(repo)("doc", "routes")

    assert [(r.page.title, r.snippet) for r in results] == [("Routes", "Les routes de l'API.")]


def test_find_pages_by_title_or_path_titles_first(repo):
    repo.add_page("doc", "accueil/architecture/api/routes", "Routes")
    repo.add_page("doc", "accueil/apiculture", "Apiculture")

    found = FindPages(repo)("doc", "api")

    assert [(str(p.id), p.title, p.path) for p in found] == [
        ("accueil/apiculture", "Apiculture", "Accueil"),
        ("accueil/architecture/api", "API", "Accueil › Architecture"),
        ("accueil/architecture/api/routes", "Routes", "Accueil › Architecture › API"),
    ]


def test_find_pages_in_titles_only(repo):
    repo.add_page("doc", "accueil/architecture/api/routes", "Routes")

    assert [p.title for p in FindPages(repo)("doc", "archi", in_path=False)] == ["Architecture"]


def test_find_pages_without_words_gives_the_first_pages_and_is_limited(repo):
    for i in range(30):
        repo.add_page("doc", f"accueil/p{i:02}", f"Page {i}")

    found = FindPages(repo)("doc", "", limit=5)

    assert [p.title for p in found] == ["Accueil", "Architecture", "API", "Glossaire", "Page 0"]


def test_search_with_empty_query_returns_nothing(repo):
    assert SearchPages(repo)("doc", "   ") == []


def test_search_results_are_limited(repo):
    for i in range(30):
        repo.add_page("doc", f"accueil/p{i}", f"Page {i}", "commun")

    assert len(SearchPages(repo)("doc", "commun")) == SearchPages.LIMIT


def test_save_page_source_then_read_it_back(repo):
    version = GetPageSource(repo)("doc", PageId.parse("accueil")).version

    SavePageSource(repo)("doc", PageId.parse("accueil"), "Nouveau.", version)

    assert GetPageSource(repo)("doc", PageId.parse("accueil")).markdown == "Nouveau."


def test_save_page_source_on_an_outdated_version_is_refused(repo):
    version = GetPageSource(repo)("doc", PageId.parse("accueil")).version
    SavePageSource(repo)("doc", PageId.parse("accueil"), "Premier.", version)

    with pytest.raises(VersionConflict):
        SavePageSource(repo)("doc", PageId.parse("accueil"), "Second.", version)


def test_rename_page(repo):
    version = GetPageSource(repo)("doc", PageId.parse("accueil/glossaire")).version

    RenamePage(repo)("doc", PageId.parse("accueil/glossaire"), "  Glossaire   métier ", version)

    assert OpenPage(repo)("doc", PageId.parse("accueil/glossaire")).page.title == "Glossaire métier"


def test_rename_page_with_empty_title_is_refused(repo):
    with pytest.raises(InvalidTitle):
        RenamePage(repo)("doc", PageId.parse("accueil/glossaire"), "  ", "v")


def test_create_workspace_names_it_from_its_title(repo):
    workspace = CreateWorkspace(repo)("  Mon   Projet ")

    assert workspace.name == "mon-projet"
    assert OpenPage(repo)("mon-projet", workspace.main_page).page.title == "Mon Projet"


def test_create_workspace_with_the_same_name_is_refused(repo):
    CreateWorkspace(repo)("Mon projet")

    with pytest.raises(AlreadyExists):
        CreateWorkspace(repo)("mon PROJET !")


def test_create_workspace_without_a_usable_name_is_refused(repo):
    with pytest.raises(InvalidTitle):
        CreateWorkspace(repo)("???")


def test_edit_blocks_applies_the_command_on_the_current_version(repo):
    repo.set_chunks("doc", "accueil", ("a", "b"))
    version = OpenPage(repo)("doc", PageId.parse("accueil")).page.version

    view = EditBlocks(repo)("doc", PageId.parse("accueil"), version, InsertBlock(1, "x"))

    assert view.page.block_sources == ("a", "x", "b")


def test_edit_blocks_on_an_outdated_version_is_refused(repo):
    repo.set_chunks("doc", "accueil", ("a", "b"))

    with pytest.raises(VersionConflict):
        EditBlocks(repo)("doc", PageId.parse("accueil"), "perimee", DeleteBlock(0))


def test_create_child_page_inserts_a_link_where_it_is_created(repo):
    repo.set_chunks("doc", "accueil", ("a", "b"))
    version = OpenPage(repo)("doc", PageId.parse("accueil")).page.version

    child = CreateChildPage(repo)("doc", PageId.parse("accueil"), "  Nouvelle   Page ", 1, version)

    assert child == PageSummary(PageId.parse("accueil/nouvelle-page"), "Nouvelle Page")
    assert OpenPage(repo)("doc", PageId.parse("accueil")).page.block_sources == (
        "a",
        "[Nouvelle Page](accueil/nouvelle-page)",
        "b",
    )
    assert OpenPage(repo)("doc", child.id).page.title == "Nouvelle Page"


def test_create_child_page_with_its_content(repo):
    repo.set_chunks("doc", "accueil", ("a",))
    version = OpenPage(repo)("doc", PageId.parse("accueil")).page.version

    child = CreateChildPage(repo)("doc", PageId.parse("accueil"), "Nouvelle", 1, version, "Le contenu.")

    assert GetPageSource(repo)("doc", child.id).markdown == "Le contenu."


def test_create_child_page_with_content_rolls_back_entirely_if_the_page_changed(repo, monkeypatch):
    repo.set_chunks("doc", "accueil", ("a",))
    version = OpenPage(repo)("doc", PageId.parse("accueil")).page.version

    def conflict(*args):
        raise VersionConflict("accueil")

    monkeypatch.setattr(repo, "write_blocks", conflict)

    with pytest.raises(VersionConflict):
        CreateChildPage(repo)("doc", PageId.parse("accueil"), "Nouvelle", 0, version, "Le contenu.")
    assert not repo.page_exists("doc", PageId.parse("accueil/nouvelle"))


def test_create_child_page_with_a_taken_name_is_refused_and_changes_nothing(repo):
    repo.set_chunks("doc", "accueil", ("a",))
    version = OpenPage(repo)("doc", PageId.parse("accueil")).page.version

    with pytest.raises(AlreadyExists):
        CreateChildPage(repo)("doc", PageId.parse("accueil"), "ARCHITECTURE !", 0, version)
    assert OpenPage(repo)("doc", PageId.parse("accueil")).page.block_sources == ("a",)


def test_create_child_page_on_an_outdated_version_creates_nothing(repo):
    repo.set_chunks("doc", "accueil", ("a",))

    with pytest.raises(VersionConflict):
        CreateChildPage(repo)("doc", PageId.parse("accueil"), "Nouvelle", 0, "perimee")
    assert not repo.page_exists("doc", PageId.parse("accueil/nouvelle"))


def test_create_child_page_rolls_back_if_the_page_changed_while_creating(repo, monkeypatch):
    repo.set_chunks("doc", "accueil", ("a",))
    version = OpenPage(repo)("doc", PageId.parse("accueil")).page.version

    def conflict(*args):
        raise VersionConflict("accueil")

    monkeypatch.setattr(repo, "write_blocks", conflict)

    with pytest.raises(VersionConflict):
        CreateChildPage(repo)("doc", PageId.parse("accueil"), "Nouvelle", 0, version)
    assert not repo.page_exists("doc", PageId.parse("accueil/nouvelle"))


API = PageId.parse("accueil/architecture/api")
ARCHI = PageId.parse("accueil/architecture")


def test_deleting_a_page_sends_it_to_the_trash_with_its_children(repo):
    entry = DeletePage(repo)("doc", ARCHI)

    assert entry.title == "Architecture" and entry.pages == 2
    assert not repo.page_exists("doc", ARCHI)
    assert not repo.page_exists("doc", API)
    assert ListTrash(repo)("doc") == [entry]


def test_the_main_page_cannot_be_deleted(repo):
    with pytest.raises(CannotDeleteMainPage):
        DeletePage(repo)("doc", PageId.parse("accueil"))


def test_links_to_a_page_in_the_trash_lead_nowhere(repo):
    repo.set_blocks("doc", "accueil", (Paragraph((Span("x", link=PageLink(ARCHI)),)),))

    DeletePage(repo)("doc", ARCHI)

    assert OpenPage(repo)("doc", PageId.parse("accueil")).missing_pages == {ARCHI}


def test_restoring_brings_the_page_back_in_place_with_its_children_and_links_work_again(repo):
    repo.set_blocks("doc", "accueil", (Paragraph((Span("x", link=PageLink(ARCHI)),)),))
    entry = DeletePage(repo)("doc", ARCHI)

    restored = RestorePage(repo)("doc", entry.id)

    assert restored == ARCHI
    assert repo.page_exists("doc", API)
    assert OpenPage(repo)("doc", PageId.parse("accueil")).missing_pages == frozenset()
    assert ListTrash(repo)("doc") == []


def test_a_page_whose_parent_is_still_in_the_trash_is_restored_under_the_main_page(repo):
    child_entry = DeletePage(repo)("doc", API)
    DeletePage(repo)("doc", ARCHI)

    restored = RestorePage(repo)("doc", child_entry.id)

    assert restored == PageId.parse("accueil/api")


def test_restoring_where_the_name_is_taken_is_refused(repo):
    entry = DeletePage(repo)("doc", ARCHI)
    repo.add_page("doc", "accueil/architecture", "Nouvelle architecture")

    with pytest.raises(AlreadyExists):
        RestorePage(repo)("doc", entry.id)


def test_backlinks_are_the_pages_linking_to_a_page(repo):
    repo.set_blocks("doc", "accueil", (Paragraph((Span("x", link=PageLink(ARCHI)),)),))
    repo.set_blocks("doc", "accueil/glossaire", (Paragraph((Span("y", link=PageLink(ARCHI)),)),))
    repo.set_blocks("doc", "accueil/architecture/api", (Paragraph((Span("z", link=PageLink(API)),)),))

    assert GetBacklinks(repo)("doc", ARCHI) == [summary("accueil", "Accueil"), summary("accueil/glossaire", "Glossaire")]


def test_a_page_linking_to_itself_is_not_a_backlink(repo):
    repo.set_blocks("doc", "accueil/architecture", (Paragraph((Span("moi", link=PageLink(ARCHI)),)),))

    assert GetBacklinks(repo)("doc", ARCHI) == []


def test_backlinks_do_not_open_every_page(repo, monkeypatch):
    """Affichées sous chaque page : relire tout le wiki à chaque fois ralentit tout l'affichage."""
    repo.set_blocks("doc", "accueil", (Paragraph((Span("a", link=PageLink(ARCHI)),)),))
    opened = []
    get_page = repo.get_page
    monkeypatch.setattr(repo, "get_page", lambda ws, pid: opened.append(pid) or get_page(ws, pid))
    monkeypatch.setattr(repo, "list_children", lambda *_: pytest.fail("enfants listés page par page"))

    assert GetBacklinks(repo)("doc", ARCHI) == [summary("accueil", "Accueil")]
    assert opened in ([], [ARCHI])


def test_backlinks_of_an_unknown_page(repo):
    with pytest.raises(PageNotFound):
        GetBacklinks(repo)("doc", PageId.parse("accueil/absente"))


def test_link_to_page_gives_the_markdown_of_a_link_from_one_page_to_another(repo):
    assert LinkToPage(repo)("doc", PageId.parse("accueil"), ARCHI) == "[Architecture](accueil/architecture)"


def test_link_to_an_unknown_page_is_refused(repo):
    with pytest.raises(PageNotFound):
        LinkToPage(repo)("doc", PageId.parse("accueil"), PageId.parse("accueil/absente"))


def test_append_to_page_adds_blocks_at_the_end_of_the_current_version(repo):
    repo.set_chunks("doc", "accueil", ("a", "b"))

    AppendToPage(repo)("doc", PageId.parse("accueil"), "c\n\n- d")

    assert OpenPage(repo)("doc", PageId.parse("accueil")).page.block_sources == ("a", "b", "c\n\n- d")


def test_read_page_gives_its_view_and_its_markdown_at_the_same_version(repo):
    reading = ReadPage(repo)("doc", PageId.parse("accueil/architecture"))

    assert reading.view.page.title == "Architecture"
    assert reading.view.children == (summary("accueil/architecture/api", "API"),)
    assert reading.source.version == reading.view.page.version
    assert reading.source.markdown == GetPageSource(repo)("doc", PageId.parse("accueil/architecture")).markdown


def test_create_page_at_end_links_it_after_the_last_block_of_its_parent(repo):
    repo.set_chunks("doc", "accueil", ("Bienvenue.", "Suite."))

    child = CreatePageAtEnd(repo)("doc", PageId.parse("accueil"), "Notes", "Contenu.").page

    assert child == summary("accueil/notes", "Notes")
    sources = OpenPage(repo)("doc", PageId.parse("accueil")).page.block_sources
    assert sources[:2] == ("Bienvenue.", "Suite.")
    assert len(sources) == 3 and "notes" in sources[2]
    assert GetPageSource(repo)("doc", child.id).markdown.strip() == "Contenu."


def test_read_page_takes_view_and_markdown_from_one_single_read(repo, monkeypatch):
    repo.set_chunks("doc", "accueil", ("Avant.",))

    def second_read(*_):
        raise AssertionError("une seconde lecture pourrait voir un autre état de la page")

    monkeypatch.setattr(repo, "read_source", second_read)

    reading = ReadPage(repo)("doc", PageId.parse("accueil"))

    assert reading.source.markdown == "Avant."
    assert reading.view.page.version == reading.source.version


# --- Propriétés ---


def page_version(repo, page="accueil"):
    return OpenPage(repo)("doc", PageId.parse(page)).page.version


def test_set_a_text_property_then_change_it(repo):
    SetProperty(repo)("doc", PageId.parse("accueil"), " source ", "https://a.b", page_version(repo))
    SetProperty(repo)("doc", PageId.parse("accueil"), "source", "https://c.d", page_version(repo))

    assert OpenPage(repo)("doc", PageId.parse("accueil")).page.properties == (Property("source", "https://c.d"),)


def test_a_property_that_is_not_text_cannot_be_changed_nor_removed(repo):
    repo.set_properties("doc", "accueil", (Property("tags", "a, b", editable=False),))

    with pytest.raises(InvalidProperty):
        SetProperty(repo)("doc", PageId.parse("accueil"), "tags", "c", page_version(repo))
    with pytest.raises(InvalidProperty):
        RemoveProperty(repo)("doc", PageId.parse("accueil"), "tags", page_version(repo))


def test_remove_a_property(repo):
    SetProperty(repo)("doc", PageId.parse("accueil"), "source", "x", page_version(repo))

    RemoveProperty(repo)("doc", PageId.parse("accueil"), "source", page_version(repo))

    assert OpenPage(repo)("doc", PageId.parse("accueil")).page.properties == ()


def test_removing_a_missing_property_is_refused(repo):
    with pytest.raises(PropertyNotFound):
        RemoveProperty(repo)("doc", PageId.parse("accueil"), "absente", page_version(repo))


def test_the_title_is_not_a_property(repo):
    with pytest.raises(InvalidProperty):
        SetProperty(repo)("doc", PageId.parse("accueil"), "title", "x", page_version(repo))


def test_create_child_page_with_properties(repo):
    child = CreateChildPage(repo)(
        "doc", PageId.parse("accueil"), "Nouvelle", 0, page_version(repo), "Texte.", {" source ": "https://a.b"}
    )

    assert OpenPage(repo)("doc", child.id).page.properties == (Property("source", "https://a.b"),)


# --- Pièces jointes ---


def test_attach_a_file_inserts_its_block_where_asked(repo):
    repo.set_chunks("doc", "accueil", ("a", "b"))

    path = AttachFile(repo, max_bytes=100)("doc", PageId.parse("accueil"), "C:\\docs\\rapport.pdf", io.BytesIO(b"%PDF"), 1, page_version(repo))

    assert path == "accueil/rapport.pdf"
    assert OpenPage(repo)("doc", PageId.parse("accueil")).page.block_sources == ("a", "[rapport.pdf](accueil/rapport.pdf)", "b")


def test_attach_on_an_outdated_version_keeps_nothing(repo):
    repo.set_chunks("doc", "accueil", ("a",))

    with pytest.raises(VersionConflict):
        AttachFile(repo, max_bytes=100)("doc", PageId.parse("accueil"), "a.pdf", io.BytesIO(b"x"), 0, "perimee")
    assert not repo.attachment_exists("doc", "accueil/a.pdf")


def test_attach_rolls_back_the_file_if_the_page_changed_meanwhile(repo, monkeypatch):
    repo.set_chunks("doc", "accueil", ("a",))
    version = page_version(repo)

    def conflict(*args):
        raise VersionConflict("accueil")

    monkeypatch.setattr(repo, "write_blocks", conflict)

    with pytest.raises(VersionConflict):
        AttachFile(repo, max_bytes=100)("doc", PageId.parse("accueil"), "a.pdf", io.BytesIO(b"x"), 0, version)
    assert not repo.attachment_exists("doc", "accueil/a.pdf")


def test_a_markdown_file_is_not_an_attachment(repo):
    with pytest.raises(InvalidAttachment):
        AttachFile(repo, max_bytes=100)("doc", PageId.parse("accueil"), "page.md", io.BytesIO(b"x"), 0, page_version(repo))


def test_open_page_marks_links_to_missing_files(repo):
    repo.set_blocks("doc", "accueil", (Paragraph((Span("x", link=FileLink("accueil/absent.pdf")),)),))

    assert OpenPage(repo)("doc", PageId.parse("accueil")).missing_files == frozenset({"accueil/absent.pdf"})


# --- Supprimer pour de bon depuis la corbeille, une ou plusieurs pages ---


def test_several_pages_are_deleted_for_good_from_the_trash(repo):
    archi = DeletePage(repo)("doc", PageId.parse("accueil/architecture"))
    glossaire = DeletePage(repo)("doc", PageId.parse("accueil/glossaire"))

    PurgeTrash(repo)("doc", [archi.id, glossaire.id])

    assert ListTrash(repo)("doc") == []


def test_nothing_is_deleted_when_one_entry_is_unknown(repo):
    archi = DeletePage(repo)("doc", PageId.parse("accueil/architecture"))

    with pytest.raises(TrashEntryNotFound):
        PurgeTrash(repo)("doc", [archi.id, "inconnue"])
    assert [e.id for e in ListTrash(repo)("doc")] == [archi.id]


# --- MindMapping : l'autre outil du workspace ---


class MindMaps:
    def __init__(self, pages):
        self.pages = pages

    def read(self, workspace):
        return self.pages.get(workspace)


def test_the_mindmapping_of_a_workspace_is_opened(repo):
    carte = Page(PageId.parse("doc"), "Carte", ())

    assert OpenMindMap(repo, MindMaps({"doc": carte}))("doc") == carte
    assert OpenMindMap(repo, MindMaps({}))("doc") is None


def test_the_mindmapping_of_an_unknown_workspace_is_refused(repo):
    with pytest.raises(WorkspaceNotFound):
        OpenMindMap(repo, MindMaps({}))("inconnu")
