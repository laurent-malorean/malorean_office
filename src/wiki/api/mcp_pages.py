"""Les outils MCP des pages : chercher et lire, écrire, ranger, importer depuis une adresse."""

from __future__ import annotations

from mcp.server.mcpserver import Context, MCPServer
from pydantic import BaseModel

from wiki.api.ai_models import (
    CreatedPage,
    ImportedPage,
    LinkReport,
    PageContent,
    PageRef,
    Saved,
    SearchResult,
    Trashed,
    Tree,
    WorkspaceItem,
    page_content,
    saved,
    branch_out,
)
from wiki.application.ports import WorkspaceRepository
from wiki.application.ai_writing import (
    AppendToPage,
    ChangePropertyNow,
    CreatePageAtEnd,
    ReadPage,
    ReplacePage,
    RenamePageNow,
    ReplaceSection,
)
from wiki.application.imports import ImportPageAtEnd, ImportPdfAtEnd, SetTranscript
from wiki.application.reading import GetPageTree, ListWorkspaces, OpenPage, SearchPages
from wiki.application.trash import DeletePage, RestorePage
from wiki.application.writing import MovePage
from wiki.api.mcp_common import OVERWRITE, READ, WRITE, allowed_workspaces, author, parse, run, target


class WorkspaceList(BaseModel):
    workspaces: list[WorkspaceItem]


def register_reading_tools(server: MCPServer, repository: WorkspaceRepository) -> None:
    """Chercher et lire : les workspaces, la recherche, l'arborescence, une page."""
    get_tree = GetPageTree(repository)
    search = SearchPages(repository)
    read = ReadPage(repository)
    list_all = ListWorkspaces(repository)
    open_page = OpenPage(repository)

    @server.tool(description="Cherche les pages contenant tous les mots donnés (sans tenir compte des majuscules "
                 "ni des accents), dans un workspace, ou à défaut dans tous les workspaces accessibles. Meilleurs "
                 "résultats d'abord, avec un extrait et le workspace de chaque page.", annotations=READ)
    def search_pages(workspace: str, query: str, ctx: Context) -> list[SearchResult]:
        name = target(ctx, workspace)
        return run(lambda: [
            SearchResult(workspace=name, page=str(m.page.id), title=m.page.title, snippet=m.snippet)
            for m in search(name, query)
        ])

    @server.tool(description="Les workspaces accessibles, avec leur page principale. Les workspaces sont "
                 "indépendants : chaque autre outil porte sur celui donné en paramètre.", annotations=READ)
    def list_workspaces(ctx: Context) -> WorkspaceList:
        allowed = allowed_workspaces(ctx)
        return run(lambda: WorkspaceList(workspaces=[
            WorkspaceItem(workspace=w.name, main_page=str(w.main_page), title=open_page(w.name, w.main_page).page.title)
            for w in list_all()
            if allowed is None or w.name in allowed
        ]))

    @server.tool(description="Une page (la page principale si page est omis) puis ses sous-pages directes, dans "
                 "l'ordre ; has_children dit si une sous-page a elle-même des sous-pages : rappeler avec page pour "
                 "descendre. Pour trouver une page, search_pages est plus direct.", annotations=READ)
    def get_page_tree(workspace: str, ctx: Context, page: str | None = None) -> Tree:
        name = target(ctx, workspace)
        return run(lambda: branch_out(name, parse(page) if page else None, get_tree))

    @server.tool(description="Lit une page (chemin donné par search_pages ou get_page_tree) : titre, contenu "
                 "Markdown, version, chemin depuis la page principale, pages enfants, propriétés ; et ce qui est à "
                 "réparer : liens à corriger (links_to_fix), liens cassés (broken_links), sous-pages sans lien dans le "
                 "contenu, affichées en bas de la page (unlinked_children).", annotations=READ)
    def read_page(workspace: str, page: str, ctx: Context) -> PageContent:
        name = target(ctx, workspace)
        return run(lambda: page_content(name, page, read(name, parse(page))))


def register_writing_tools(server: MCPServer, repository: WorkspaceRepository) -> None:
    """Écrire une page : la créer, la compléter."""
    create_at_end = CreatePageAtEnd(repository)
    append = AppendToPage(repository)

    @server.tool(description="Crée une page sous une page existante (un lien vers elle est ajouté à la fin de la "
                 "page parente, ou à la fin de la section « section », un titre de la page parente comme « FR »), avec "
                 "éventuellement son contenu Markdown et ses propriétés (dont « source »). Refusé si une page voisine porte "
                 "déjà ce titre, ou si la section est absente ou en double. Pour une page faite d'une adresse (page web ou "
                 "PDF), utiliser import_page à la place.",
                 annotations=WRITE)
    def create_page(
        workspace: str,
        parent: str,
        title: str,
        ctx: Context,
        markdown: str = "",
        properties: dict[str, str] | None = None,
        section: str | None = None,
    ) -> CreatedPage:
        name = target(ctx, workspace)

        def create() -> CreatedPage:
            created = create_at_end(name, parse(parent), title, markdown, properties or {}, section)
            return CreatedPage(
                workspace=name, page=str(created.page.id), title=created.page.title, **LinkReport.of(created.links)
            )

        return run(create)

    @server.tool(description="Ajoute du Markdown à la fin d'une page existante, ou à la fin d'une de ses sections "
                 "(section : un titre de la page, ex. « FR »), sans toucher au reste.", annotations=WRITE)
    def append_to_page(
        workspace: str, page: str, markdown: str, ctx: Context, section: str | None = None
    ) -> Saved:
        name = target(ctx, workspace)
        return run(lambda: saved(name, page, append(name, parse(page), markdown, section, author(ctx))))


def register_editing_tools(server: MCPServer, repository: WorkspaceRepository) -> None:
    """Modifier une page : une section, la page entière, une propriété."""
    replace = ReplacePage(repository)
    change_property = ChangePropertyNow(repository)
    replace_in_section = ReplaceSection(repository)

    @server.tool(description="Remplace le contenu d'une seule section d'une page (les blocs sous un titre, jusqu'au "
                 "titre suivant de même niveau ou de niveau supérieur) ; le titre et le reste de la page ne changent pas. "
                 "À préférer à replace_page pour modifier une partie de page. Un texte vide vide la section. Refusé si "
                 "le titre est absent ou en double.", annotations=OVERWRITE)
    def replace_section(workspace: str, page: str, section: str, markdown: str, ctx: Context) -> Saved:
        name = target(ctx, workspace)
        return run(lambda: saved(name, page, replace_in_section(name, parse(page), section, markdown, author(ctx))))

    @server.tool(description="Remplace tout le contenu d'une page (sans le titre). Lire la page d'abord (read_page) "
                 "et donner sa version : si la page a changé entre-temps, c'est refusé et il faut la relire.",
                 annotations=OVERWRITE)
    def replace_page(workspace: str, page: str, markdown: str, version: str, ctx: Context) -> Saved:
        name = target(ctx, workspace)
        return run(lambda: saved(name, page, replace(name, parse(page), markdown, version, author(ctx))))

    @server.tool(description="Ajoute ou change une propriété texte d'une page (par exemple « source » : l'adresse "
                 "d'où vient le contenu), ou la retire avec value à null. Le reste de la page ne change pas.",
                 annotations=WRITE)
    def set_page_property(
        workspace: str, page: str, name: str, value: str | None, ctx: Context
    ) -> Saved:
        target_workspace = target(ctx, workspace)
        return run(lambda: Saved(
            workspace=target_workspace,
            page=page,
            version=change_property(target_workspace, parse(page), name, value).version,
        ))


def register_management_tools(server: MCPServer, repository: WorkspaceRepository) -> None:
    """Ranger : renommer, mettre à la corbeille, restaurer, déplacer."""
    read = ReadPage(repository)
    move = MovePage(repository)
    rename = RenamePageNow(repository)
    delete = DeletePage(repository)
    restore = RestorePage(repository)

    @server.tool(name="rename_page", description="Change le titre d'une page ; elle garde sa place et son chemin, ses "
                 "liens restent valables.", annotations=WRITE)
    def rename_page_tool(workspace: str, page: str, title: str, ctx: Context) -> PageRef:
        name = target(ctx, workspace)

        def run_rename() -> PageRef:
            rename(name, parse(page), title)
            return PageRef(workspace=name, page=page, title=read(name, parse(page)).view.page.title)

        return run(run_rename)

    @server.tool(name="delete_page", description="Met une page à la corbeille, avec ses sous-pages et ses pièces "
                 "jointes ; restaurable avec restore_page (trash_id de la réponse) ou depuis la corbeille du wiki. Les "
                 "liens vers elle ne mènent plus nulle part tant qu'elle y est. Seulement sur demande explicite. "
                 "La page principale ne peut pas être supprimée.", annotations=OVERWRITE)
    def delete_page_tool(workspace: str, page: str, ctx: Context) -> Trashed:
        name = target(ctx, workspace)

        def run_delete() -> Trashed:
            entry = delete(name, parse(page))
            return Trashed(workspace=name, page=page, title=entry.title, pages=entry.pages, trash_id=entry.id)

        return run(run_delete)

    @server.tool(name="restore_page", description="Restaure une page mise à la corbeille (trash_id donné par "
                 "delete_page), avec ses sous-pages : à sa place, ou sous la page principale si sa page parente n'existe "
                 "plus.", annotations=WRITE)
    def restore_page_tool(workspace: str, trash_id: str, ctx: Context) -> PageRef:
        name = target(ctx, workspace)

        def run_restore() -> PageRef:
            page_id = restore(name, trash_id)
            return PageRef(workspace=name, page=str(page_id), title=read(name, page_id).view.page.title)

        return run(run_restore)

    @server.tool(name="move_page", description="Range une page sous une autre page (avec ses sous-pages et ses pièces "
                 "jointes) ; son lien passe de l'ancienne page parente à la fin de la nouvelle, et tous les liens du wiki "
                 "qui la concernent sont corrigés. Refusé pour la page principale, sous elle-même ou une de ses sous-pages, "
                 "ou si le nom est déjà pris.", annotations=WRITE)
    def move_page_tool(workspace: str, page: str, parent: str, ctx: Context) -> PageRef:
        name = target(ctx, workspace)

        def run_move() -> PageRef:
            moved = move(name, parse(page), parse(parent))
            return PageRef(workspace=name, page=str(moved.id), title=moved.title)

        return run(run_move)


def register_import_tools(server: MCPServer, repository: WorkspaceRepository, import_pdf: ImportPdfAtEnd | None, import_page: ImportPageAtEnd | None) -> None:
    """Les pages créées depuis une adresse (page web, PDF), et la transcription donnée par l'IA."""
    set_transcript_now = SetTranscript(repository)

    @server.tool(name="set_transcript", description="Quand le wiki n'a pas pu récupérer le contenu d'une page "
                 "importée (content_imported à false) : donner son texte, lu par soi-même, le plus complet possible. "
                 "Il remplace la section « Transcript » de la page, marquée comme transcrite par une IA.",
                 annotations=WRITE)
    def set_transcript_tool(workspace: str, page: str, markdown: str, ctx: Context) -> Saved:
        name = target(ctx, workspace)
        return run(lambda: Saved(workspace=name, page=page, version=set_transcript_now(name, parse(page), markdown).version))

    if import_page is not None:

        @server.tool(name="import_page", description="Crée une page à partir d'une adresse : la source en propriété "
                     "et le contenu principal de la page (sans menus ni publicités) sous « Transcript ». Une adresse de "
                     "PDF est importée comme un PDF (transcription quelques instants plus tard). Si le wiki ne peut pas "
                     "récupérer le contenu (page en JavaScript, connexion requise, robots refusés…), la page est quand "
                     "même créée : content_imported est false et reason dit pourquoi ; donner alors son transcript avec "
                     "set_transcript. Refusé si une page voisine porte déjà ce titre. parent : page sous laquelle la "
                     "ranger (la page principale par défaut).", annotations=WRITE)
        def import_page_tool(
            workspace: str, url: str, title: str, ctx: Context, parent: str | None = None
        ) -> ImportedPage:
            name = target(ctx, workspace)

            def run_import() -> ImportedPage:
                result = import_page(name, url, title, parse(parent) if parent else None)
                return ImportedPage(
                    workspace=name, page=str(result.page.id), title=result.page.title,
                    content_imported=result.content_imported, reason=result.reason, pending=result.pending,
                )

            return run(run_import)

    if import_pdf is not None:

        @server.tool(name="import_pdf", description="Crée une page à partir de l'adresse d'un PDF : la source en propriété, le PDF joint "
                     "sous « Raw », et sa transcription en Markdown sous « Transcript », ajoutée en arrière-plan quelques "
                     "instants plus tard (relire la page pour l'obtenir). Seulement les PDF ; refusé si une page voisine "
                     "porte déjà ce titre. parent : page sous laquelle la ranger (la page principale par défaut).",
                     annotations=WRITE)
        def import_pdf_tool(
            workspace: str, url: str, title: str, ctx: Context, parent: str | None = None
        ) -> PageRef:
            name = target(ctx, workspace)

            def run_import() -> PageRef:
                child = import_pdf(name, url, title, parse(parent) if parent else None)
                return PageRef(workspace=name, page=str(child.id), title=child.title)

            return run(run_import)
