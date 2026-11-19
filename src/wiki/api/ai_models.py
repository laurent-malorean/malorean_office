"""Réponses des outils du serveur MCP : ce que l'IA reçoit après une lecture ou une écriture, décrit pour elle."""

from __future__ import annotations

from pydantic import BaseModel, Field

from wiki.application.ports import LinkFix, PageNotFound
from wiki.application.ai_writing import PageReading, Written
from wiki.application.reading import GetPageTree, PageTree
from wiki.domain.kanban import is_kanban
from wiki.domain.mindmap import is_mindmap
from wiki.domain.model import PageId, page_type

DESCRIPTION = """Wiki de documentation organisé en workspaces. Chaque workspace a une page principale ;
les autres pages sont rangées les unes sous les autres. Une page est identifiée par son workspace
et son chemin (ex. workspace « doc », page « accueil/architecture »). Les workspaces sont indépendants :
chaque requête précise le sien ; avec une clé d'API, seuls ses workspaces sont accessibles. Le contenu est du Markdown :
titres (# à #####), puces, listes numérotées, cases à cocher (- [ ]), citations, callouts Obsidian
(> [!note] Titre), blocs de code, séparateurs, gras, italique, barré, code, liens. Une page peut aussi
porter des propriétés texte (nom → valeur), comme dans Obsidian ; quand le contenu vient d'internet,
indiquer son adresse dans la propriété « source ».

Liens entre pages : le chemin d'une page dans l'API (« accueil/livre/texte ») n'est pas son lien Markdown.
Un lien s'écrit relativement au dossier de la page qui le contient, avec « .md » : depuis la page
« accueil/livre », la sous-page « accueil/livre/texte » s'écrit [Texte](livre/texte.md). Un lien écrit avec
le chemin complet est corrigé par le wiki (fixed_links dans la réponse) ; un lien vers une page qui n'existe
pas est signalé (broken_links) : le corriger."""

MINDMAP_FIELD = (
    "La page est une carte mentale : son contenu n'est qu'une liste à puces (une puce de premier niveau par idée "
    "racine, les sous-puces pour ses enfants ; la note d'une idée est une citation « > … » juste sous sa puce), "
    "sans titres, paragraphes ni tableaux ; elle n'a pas de sous-pages. La lire et la modifier plutôt avec read_mindmap "
    "et les outils *_mindmap_node, nœud par nœud."
)
CRM_FIELD = (
    "La page est une fiche d'un CRM : « crm » (le CRM), « crm-dossier » (ses entreprises, personnes ou actions), "
    "« crm-entreprise », « crm-personne », « crm-action » ; absent pour une autre page. La lire et la modifier avec les "
    "outils du CRM (read_crm, read_crm_person, read_crm_company, add_crm_action, update_crm_action…)."
)
KANBAN_FIELD = (
    "La page est un tableau Kanban, tout entier dans ce Markdown : « ## » une colonne, « ### » une carte (couleur "
    "facultative « <!-- couleur: rouge --> » au bout du titre), sa description juste dessous, « #### Checklist : nom » "
    "suivi de cases « - [ ] », « #### Commentaires » suivi de « - **auteur** · AAAA-MM-JJ HH:MM · texte ». Le wiki "
    "signe et date les commentaires ajoutés ; ceux des autres ne se modifient pas. Garder ce format en le modifiant ; "
    "un tableau n'a pas de sous-pages."
)
class WorkspaceItem(BaseModel):
    workspace: str
    main_page: str = Field(description="Chemin de la page principale.")
    title: str = Field(description="Titre de la page principale.")


class SearchResult(BaseModel):
    workspace: str
    page: str = Field(description="Chemin de la page, à passer à read_page.")
    title: str
    snippet: str = Field(description="Extrait autour des mots trouvés.")


class TreeItem(BaseModel):
    page: str
    title: str
    depth: int = Field(description="0 pour la page principale, 1 pour ses enfants, etc.")
    has_children: bool = Field(description="Vrai si la page a des sous-pages : get_page_tree avec cette page les donne.")


class Tree(BaseModel):
    workspace: str
    pages: list[TreeItem]


class ChildPage(BaseModel):
    page: str
    title: str


class FixedLink(BaseModel):
    written: str
    fixed: str


class PageContent(BaseModel):
    workspace: str
    page: str
    title: str
    version: str = Field(description="À renvoyer à replace_page pour remplacer le contenu.")
    markdown: str
    path: list[str] = Field(description="Titres de la page principale jusqu'à cette page.")
    children: list[ChildPage]
    properties: dict[str, str] = Field(description="Propriétés de la page (nom → valeur), par exemple sa source.")
    mindmap: bool = Field(False, description=MINDMAP_FIELD)
    kanban: bool = Field(False, description=KANBAN_FIELD)
    crm: str | None = Field(None, description=CRM_FIELD)
    links_to_fix: list[FixedLink] = Field(
        [], description="Liens écrits avec le chemin de la page dans le workspace : ils ne mènent nulle part ; "
        "fixed est le bon lien. Les réécrire, par exemple avec replace_page (le wiki les corrige à l'écriture)."
    )
    broken_links: list[str] = Field([], description="Liens vers des pages qui n'existent pas.")
    unlinked_children: list[ChildPage] = Field(
        [], description="Sous-pages sans lien dans le contenu : le wiki les affiche en bas de la page. "
        "Ajouter leur lien à l'endroit voulu."
    )


class PageRef(BaseModel):
    workspace: str
    page: str
    title: str


class ImportedPage(BaseModel):
    workspace: str
    page: str
    title: str
    content_imported: bool = Field(description="Le contenu a-t-il été récupéré par le wiki ?")
    reason: str | None = Field(description="Pourquoi il ne l'a pas été (alors, fournir son transcript avec set_transcript).")
    pending: bool = Field(description="PDF : la transcription arrive quelques instants plus tard.")


class LinkReport(BaseModel):
    """Liens d'un Markdown écrit par l'IA, vérifiés par le wiki."""

    fixed_links: list[FixedLink] = Field(
        [], description="Liens écrits avec le chemin de la page dans le workspace, corrigés en lien relatif."
    )
    broken_links: list[str] = Field([], description="Liens vers des pages qui n'existent pas : à corriger.")

    @staticmethod
    def of(links: LinkFix) -> dict:
        return {
            "fixed_links": [FixedLink(written=w, fixed=f) for w, f in links.fixed],
            "broken_links": list(links.broken),
        }


class Saved(LinkReport):
    workspace: str
    page: str
    version: str
    removed_blocks: list[str] = Field(
        [], description="Début des blocs qui ont disparu de la page : vérifier que c'était voulu."
    )
    unlinked_children: list[ChildPage] = Field(
        [], description="Sous-pages qui étaient liées et ne le sont plus (affichées en bas de la page) : remettre "
        "leur lien si ce n'était pas voulu."
    )


def saved(workspace: str, page: str, written: Written) -> Saved:
    return Saved(
        workspace=workspace,
        page=page,
        version=written.version,
        removed_blocks=list(written.removed),
        unlinked_children=[ChildPage(page=str(c.id), title=c.title) for c in written.unlinked],
        **LinkReport.of(written.links),
    )


class Trashed(BaseModel):
    workspace: str
    page: str
    title: str
    pages: int = Field(description="Nombre de pages mises à la corbeille : la page et ses sous-pages.")
    trash_id: str = Field(description="À donner pour restaurer la page.")


class CreatedPage(PageRef, LinkReport):
    pass


def branch_out(workspace: str, page: PageId | None, get_tree: GetPageTree) -> Tree:
    """Une page (la page principale par défaut) suivie de ses sous-pages directes, dans l'ordre :
    l'IA descend d'un niveau à la fois, quelle que soit la taille du wiki."""
    if page is None:
        page = get_tree(workspace, open=()).page.id  # la page principale
    node = get_tree(workspace, open=page.lineage)  # la page et ses parents dépliés : rien d'autre n'est lu
    while node.page.id != page:
        node = next((child for child in node.children if child.page.id in page.lineage), None)
        if node is None:
            raise PageNotFound(str(page))

    def item(tree: PageTree) -> TreeItem:
        return TreeItem(page=str(tree.page.id), title=tree.page.title, depth=len(tree.page.id.segments) - 1, has_children=tree.has_children)

    return Tree(workspace=workspace, pages=[item(node), *(item(child) for child in node.children)])


def page_content(workspace: str, page: str, reading: PageReading) -> PageContent:
    """Une page lue par une IA."""
    view, source = reading.view, reading.source
    return PageContent(
        workspace=workspace,
        page=page,
        title=view.page.title,
        version=source.version,
        markdown=source.markdown,
        path=[s.title for s in view.breadcrumb],
        children=[ChildPage(page=str(c.id), title=c.title) for c in view.children],
        properties={p.name: p.value for p in view.page.properties},
        mindmap=is_mindmap(view.page),
        kanban=is_kanban(view.page),
        crm=crm_kind(view.page),
        links_to_fix=[FixedLink(written=w, fixed=f) for w, f in reading.links.fixed] if reading.links else [],
        broken_links=list(reading.links.broken) if reading.links else [],
        unlinked_children=[ChildPage(page=str(c.id), title=c.title) for c in view.unlinked_children],
    )


def crm_kind(page) -> str | None:
    """La sorte de fiche du CRM qu'est la page (son type), ou None."""
    kind = page_type(page)
    return kind if kind == "crm" or kind.startswith("crm-") else None
