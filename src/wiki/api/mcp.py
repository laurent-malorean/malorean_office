"""Serveur MCP, pour brancher le wiki sur une IA (plugin ChatGPT, Claude…) : les opérations du wiki sous forme
d'outils MCP, décrites pour une IA.

Servi en « Streamable HTTP » à /api/mcp, protégé comme le reste de l'API. La clé d'API se donne par
« Authorization: Bearer <clé> », ou, pour une IA qui ne sait pas envoyer d'en-tête, dans l'adresse :
/api/mcp/<clé>. Une clé ne donne accès qu'à son workspace.
"""

from __future__ import annotations

from collections.abc import Callable

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel
from starlette.requests import Request
from starlette.routing import BaseRoute

from wiki.api.errors import error_message
from wiki.api.ai_models import (
    DESCRIPTION,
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
from wiki.api.ai_mindmaps import COLOR_FIELD, AiMindMap, AiMindMaps, AiNodeChange
from wiki.api.ai_crm import STATUS_FIELD, AiCompany, AiCrm, AiCrmTools, AiPerson
from wiki.api.scope import check_workspace, key_workspaces
from wiki.application.ports import WorkspaceNotFound, WorkspaceRepository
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
from wiki.domain.model import InvalidPageId, PageId

MCP_PATH = "/api/mcp"


class WorkspaceList(BaseModel):
    workspaces: list[WorkspaceItem]

READ = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)
OVERWRITE = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False)

INSTRUCTIONS = (
    DESCRIPTION
    + """

Avant de répondre sur le contenu du wiki : chercher (search_pages) puis lire les pages utiles (read_page),
et citer les pages utilisées. Pour écrire : créer une page (create_page) sous la page la plus pertinente,
compléter une page (append_to_page, éventuellement sous un titre), ou modifier une seule section
(replace_section) ; ne remplacer une page entière (replace_page) que sur demande, après l'avoir relue,
et vérifier dans la réponse les blocs disparus (removed_blocks) et les sous-pages qui ne sont plus liées
(unlinked_children). Ne mettre une page à la corbeille (delete_page) que sur demande explicite. Quand le contenu vient d'internet, indiquer son adresse dans la propriété « source »
(paramètre properties de create_page, ou set_page_property).

Cartes mentales (pages lues avec mindmap à true) : les créer avec create_mindmap, les lire avec read_mindmap et
les modifier nœud par nœud (add_mindmap_node, update_mindmap_node, move_mindmap_node, delete_mindmap_node),
plutôt que de réécrire la page ; après chaque opération, utiliser les chemins de nœuds de la réponse. Une carte
n'a pas de sous-pages.

Tableaux Kanban (pages lues avec kanban à true) : tout le tableau est dans le Markdown de la page ; le modifier
(replace_section sur une colonne, ou replace_page) en gardant son format : « ## » une colonne, « ### » une carte,
sa description dessous, « #### Checklist : nom » et ses cases, « #### Commentaires » et
« - **auteur** · AAAA-MM-JJ HH:MM · texte » : le wiki signe et date lui-même les commentaires ajoutés ;
ceux des autres ne se modifient ni ne se suppriment (refusé). Un tableau n'a pas de sous-pages.

CRM (pages lues avec crm à true) : un CRM range ses entreprises, ses personnes et ses actions, une page chacune,
dans ses dossiers. Le lire avec read_crm (personnes, entreprises, toutes les actions, nombre d'actions en cours), une
fiche avec read_crm_person ou read_crm_company. Une action est un échange avec une personne : IN (elle vient vers
nous : demande, appel reçu) ou OUT (nous allons vers elle : appel, envoi) ; l'ajouter avec add_crm_action (après un
rendez-vous ou un e-mail : l'action et son résumé en description), changer son statut avec update_crm_action. Créer
une entreprise ou une personne (create_crm_company, create_crm_person) ; changer une personne d'entreprise avec
change_crm_company, jamais en modifiant ses propriétés. Les champs d'une fiche (fonction, e-mail, secteur…) se
changent avec set_page_property, ses notes avec replace_page.

Ajouter une page à partir d'une adresse (page web ou PDF : « ajoute une page avec ce lien / ce PDF ») : toujours
import_page, jamais create_page avec un lien. import_page récupère le contenu complet de la page (ou du PDF, joint
et transcrit en arrière-plan). Si sa réponse indique content_imported à false, lire la page soi-même et donner
son texte, le plus complet possible, avec set_transcript (sur la page créée)."""
)

def create_mcp(
    repository: WorkspaceRepository,
    import_pdf: ImportPdfAtEnd | None = None,
    import_page: ImportPageAtEnd | None = None,
) -> tuple[list[BaseRoute], StreamableHTTPSessionManager]:
    """Les routes du serveur MCP, et le gestionnaire de sessions à faire tourner pendant la vie de l'application."""
    server = MCPServer(name="Wiki", instructions=INSTRUCTIONS)
    get_tree = GetPageTree(repository)
    search = SearchPages(repository)
    read = ReadPage(repository)
    replace = ReplacePage(repository)
    create_at_end = CreatePageAtEnd(repository)
    append = AppendToPage(repository)
    change_property = ChangePropertyNow(repository)

    @server.tool(description="Cherche les pages contenant tous les mots donnés (sans tenir compte des majuscules "
                 "ni des accents), dans un workspace, ou à défaut dans tous les workspaces accessibles. Meilleurs "
                 "résultats d'abord, avec un extrait et le workspace de chaque page.", annotations=READ)
    def search_pages(workspace: str, query: str, ctx: Context) -> list[SearchResult]:
        name = target(ctx, workspace)
        return run(lambda: [
            SearchResult(workspace=name, page=str(m.page.id), title=m.page.title, snippet=m.snippet)
            for m in search(name, query)
        ])

    list_all = ListWorkspaces(repository)
    open_page = OpenPage(repository)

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

    set_transcript_now = SetTranscript(repository)
    mindmaps = AiMindMaps(repository)

    # --- Cartes mentales : nœud par nœud, sans réécrire la carte ---

    @server.tool(description="Lit une carte mentale (page dont read_page dit mindmap à true) : ses nœuds en arbre, "
                 "chacun avec son chemin (node : « 0 » la première racine, « 0.1 » son deuxième enfant), son texte, "
                 "sa note et sa couleur. Les chemins servent aux outils *_mindmap_node.", annotations=READ)
    def read_mindmap(workspace: str, page: str, ctx: Context) -> AiMindMap:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.read(name, parse(page)))

    @server.tool(description="Crée une carte mentale vide sous une page (son lien est ajouté à la fin de la page "
                 "parente, ou à la fin de la section « section »). Puis y ajouter des nœuds avec add_mindmap_node.",
                 annotations=WRITE)
    def create_mindmap(workspace: str, parent: str, title: str, ctx: Context, section: str | None = None) -> PageRef:
        name = target(ctx, workspace)

        def create() -> PageRef:
            summary = mindmaps.create(name, parse(parent), title, section)
            return PageRef(workspace=name, page=str(summary.id), title=summary.title)

        return run(create)

    @server.tool(description="Ajoute un nœud à une carte mentale : à la fin des enfants de parent_node, ou une "
                 f"nouvelle racine sans parent_node. Note (Markdown) et couleur ({COLOR_FIELD}) facultatives. Rend la carte "
                 "et le chemin du nouveau nœud (node).", annotations=WRITE)
    def add_mindmap_node(
        workspace: str, page: str, text: str, ctx: Context,
        parent_node: str | None = None, note: str | None = None, color: str | None = None,
    ) -> AiNodeChange:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.add(name, parse(page), text, parent_node, note, color))

    @server.tool(description="Change le texte, la note ou la couleur d'un nœud d'une carte mentale (seulement ce qui "
                 "est donné ; « » retire la note ou la couleur). Le reste de la carte ne change pas.", annotations=WRITE)
    def update_mindmap_node(
        workspace: str, page: str, node: str, ctx: Context,
        text: str | None = None, note: str | None = None, color: str | None = None,
    ) -> AiNodeChange:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.update(name, parse(page), node, text, note, color))

    @server.tool(description="Déplace un nœud d'une carte mentale, avec sa branche : à la fin des enfants de "
                 "new_parent_node, ou en racine sans new_parent_node. Refusé dans sa propre branche. Les chemins des "
                 "nœuds peuvent changer : utiliser ceux de la réponse.", annotations=WRITE)
    def move_mindmap_node(
        workspace: str, page: str, node: str, ctx: Context, new_parent_node: str | None = None
    ) -> AiNodeChange:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.move(name, parse(page), node, new_parent_node))

    @server.tool(description="Supprime un nœud d'une carte mentale, avec sa branche. Seulement sur demande. Les chemins "
                 "des nœuds suivants changent : utiliser ceux de la réponse.", annotations=OVERWRITE)
    def delete_mindmap_node(workspace: str, page: str, node: str, ctx: Context) -> AiNodeChange:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.delete(name, parse(page), node))
    # --- CRM : entreprises, personnes et actions, une page chacune ---

    crm_tools = AiCrmTools(repository)

    def fiche(name: str, summary) -> PageRef:
        return PageRef(workspace=name, page=str(summary.id), title=summary.title)

    def optional(raw: str | None) -> PageId | None:
        return parse(raw) if raw else None

    @server.tool(description="Crée un CRM vide sous une page (son lien est ajouté à la fin de la page parente, ou de "
                 "la section « section »). Puis y créer entreprises et personnes.", annotations=WRITE)
    def create_crm(workspace: str, parent: str, title: str, ctx: Context, section: str | None = None) -> PageRef:
        name = target(ctx, workspace)
        return run(lambda: fiche(name, crm_tools.create_crm(name, parse(parent), title, section)))

    @server.tool(description="Lit un CRM (page dont read_page dit crm à true) : ses entreprises, ses personnes (avec "
                 "leur nombre d'actions en cours), toutes ses actions (en cours d'abord) et le nombre d'actions en cours.",
                 annotations=READ)
    def read_crm(workspace: str, crm: str, ctx: Context) -> AiCrm:
        name = target(ctx, workspace)
        return run(lambda: crm_tools.read_crm(name, parse(crm)))

    @server.tool(description="Lit une personne d'un CRM : ses champs, son entreprise et son parcours, ses notes, ses "
                 "actions (en cours d'abord), et les personnes au même e-mail (doublon possible).", annotations=READ)
    def read_crm_person(workspace: str, person: str, ctx: Context) -> AiPerson:
        name = target(ctx, workspace)
        return run(lambda: crm_tools.read_person(name, parse(person)))

    @server.tool(description="Lit une entreprise d'un CRM : ses champs, ses notes, ses personnes avec leurs 10 "
                 "dernières actions, ses anciens contacts.", annotations=READ)
    def read_crm_company(workspace: str, company: str, ctx: Context) -> AiCompany:
        name = target(ctx, workspace)
        return run(lambda: crm_tools.read_company(name, parse(company)))

    @server.tool(description="Crée une entreprise dans un CRM, avec ses champs facultatifs (site, secteur, adresse, "
                 "telephone). Refusé si une entreprise du CRM porte déjà ce nom.", annotations=WRITE)
    def create_crm_company(workspace: str, crm: str, title: str, ctx: Context, fields: dict[str, str] | None = None) -> PageRef:
        name = target(ctx, workspace)
        return run(lambda: fiche(name, crm_tools.create_company(name, parse(crm), title, fields or {})))

    @server.tool(description="Crée une personne dans un CRM, avec ses champs facultatifs (fonction, email, telephone, "
                 "linkedin) et son entreprise (company : la page d'une entreprise du CRM ; sans elle, NODATA). Refusé si "
                 "une personne du CRM porte déjà ce nom.", annotations=WRITE)
    def create_crm_person(
        workspace: str, crm: str, title: str, ctx: Context, fields: dict[str, str] | None = None, company: str | None = None,
    ) -> PageRef:
        name = target(ctx, workspace)
        return run(lambda: fiche(name, crm_tools.create_person(name, parse(crm), title, fields or {}, optional(company))))

    @server.tool(description="Change une personne d'entreprise (company : la page d'une entreprise du CRM, ou null "
                 "pour NODATA) à une date (AAAA-MM-JJ, aujourd'hui par défaut) ; son parcours garde l'ancienne, ses "
                 "actions passées aussi.", annotations=WRITE)
    def change_crm_company(workspace: str, person: str, company: str | None, ctx: Context, date: str | None = None) -> Saved:
        name = target(ctx, workspace)
        return run(lambda: Saved(workspace=name, page=person, version=crm_tools.change_company(name, parse(person), optional(company), date)))

    @server.tool(description="Ajoute une action à une personne d'un CRM : direction IN (elle vient vers nous) ou OUT "
                 "(nous allons vers elle), un titre, une date (AAAA-MM-JJ, aujourd'hui par défaut), un canal (appel, "
                 "e-mail, rendez-vous, courrier, salon, réseau social, autre) et une description facultatifs. Une action "
                 f"IN naît en TODO ; une action OUT au statut donné, Done par défaut ({STATUS_FIELD}) Signée par la clé.",
                 annotations=WRITE)
    def add_crm_action(  # noqa: PLR0913 — un paramètre par champ : c'est le contrat de l'outil, lu par l'IA
        workspace: str, person: str, direction: str, title: str, ctx: Context, date: str | None = None,
        status: str | None = None, channel: str = "", description: str = "",
    ) -> PageRef:
        name = target(ctx, workspace)
        return run(lambda: fiche(name, crm_tools.add_action(
            name, parse(person), author(ctx), direction=direction, title=title, date=date, status=status,
            channel=channel, description=description,
        )))

    @server.tool(description=f"Modifie une action d'un CRM (page donnée par read_crm ou read_crm_person) : seulement "
                 f"ce qui est donné (statut : {STATUS_FIELD} titre, date, canal, description, direction). Son auteur, sa "
                 "personne et son entreprise ne changent pas.", annotations=WRITE)
    def update_crm_action(  # noqa: PLR0913 — un paramètre par champ : c'est le contrat de l'outil, lu par l'IA
        workspace: str, action: str, ctx: Context, status: str | None = None, title: str | None = None,
        date: str | None = None, channel: str | None = None, description: str | None = None, direction: str | None = None,
    ) -> Saved:
        name = target(ctx, workspace)
        return run(lambda: Saved(workspace=name, page=action, version=crm_tools.update_action(
            name, parse(action), status=status, title=title, date=date, channel=channel, description=description,
            direction=direction,
        )))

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

    app = server.streamable_http_app(
        streamable_http_path=MCP_PATH,
        stateless_http=True,
        json_response=True,
        # Le Host vaut l'adresse publique (tunnel) : l'accès est protégé par la clé d'API, pas par le Host.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    handler = app.routes[0]
    key_in_path = type(handler)(f"{MCP_PATH}/{{key}}", endpoint=handler.endpoint)  # type: ignore[attr-defined]
    return [handler, key_in_path], server.session_manager


def allowed_workspaces(ctx: Context) -> tuple[str, ...] | None:
    """Les workspaces de la clé d'API, ou None pour une personne connectée (tous)."""
    return key_workspaces(ctx.request_context.request)  # type: ignore[arg-type]


def author(ctx: Context) -> str:
    """Qui écrit : le nom de la clé d'API (« clé chatgpt »), ou la personne connectée."""
    return ctx.request_context.request.state.login  # type: ignore[union-attr]


def target(ctx: Context, workspace: str) -> str:
    """Le workspace visé, s'il est accessible avec la clé d'API ; les workspaces sont indépendants."""
    request: Request = ctx.request_context.request  # type: ignore[assignment]
    try:
        check_workspace(request, workspace)
    except WorkspaceNotFound as error:
        raise ToolError(error_message(error) or str(error)) from None
    return workspace


def parse(raw: str) -> PageId:
    try:
        return PageId.parse(raw)
    except InvalidPageId:
        raise ToolError(f"introuvable : {raw}") from None


def run[T](action: Callable[[], T]) -> T:
    """Exécute l'action ; une erreur métier devient un message lisible pour l'IA."""
    try:
        return action()
    except ToolError:
        raise
    except Exception as error:
        message = error_message(error)
        if message is None:
            raise
        raise ToolError(message) from None
