"""Les outils MCP des tableaux Kanban : carte par carte (une page chacune), sans réécrire le tableau."""

from __future__ import annotations

from mcp.server.mcpserver import Context, MCPServer

from wiki.api.ai_kanban import COLOR_FIELD, AiBoard, AiKanbanTools
from wiki.api.ai_models import PageRef, Saved
from wiki.api.mcp_common import READ, WRITE, fiche, parse, run, target
from wiki.application.ports import WorkspaceRepository


def register_kanban_tools(server: MCPServer, repository: WorkspaceRepository) -> None:
    """Créer et lire un tableau, ajouter, modifier et déplacer une carte."""
    kanban = AiKanbanTools(repository)

    @server.tool(description="Crée un tableau Kanban sous une page (son lien est ajouté à la fin de la page parente, ou de la "
                 "section « section »), avec trois colonnes : À faire, En cours, Fait. Puis y ajouter des cartes avec "
                 "add_kanban_card.", annotations=WRITE)
    def create_kanban(workspace: str, parent: str, title: str, ctx: Context, section: str | None = None) -> PageRef:
        name = target(ctx, workspace)
        return run(lambda: fiche(name, kanban.create(name, parse(parent), title, section)))

    @server.tool(description="Lit un tableau Kanban (page dont read_page dit kanban à true) : ses colonnes dans l'ordre, chacune "
                 "avec ses cartes dans l'ordre (page, titre, description, couleur, échéance, tags, avancement des "
                 "checklists, nombre de commentaires). La page d'une carte sert à update_kanban_card et move_kanban_card ; "
                 "son texte entier (checklists, commentaires) se lit avec read_page.", annotations=READ)
    def read_kanban(workspace: str, board: str, ctx: Context) -> AiBoard:
        name = target(ctx, workspace)
        return run(lambda: kanban.read(name, parse(board)))

    @server.tool(description="Ajoute une carte à la fin d'une colonne d'un tableau Kanban (column : son titre, donné par "
                 f"read_kanban), avec une description (Markdown), une couleur ({COLOR_FIELD}), une échéance (AAAA-MM-JJ) et "
                 "des tags (des mots courts, sans virgule) facultatifs.", annotations=WRITE)
    def add_kanban_card(  # noqa: PLR0913 — un paramètre par champ : c'est le contrat de l'outil, lu par l'IA
        workspace: str, board: str, column: str, title: str, ctx: Context, description: str = "", color: str = "",
        due: str = "", tags: list[str] | None = None,
    ) -> PageRef:
        name = target(ctx, workspace)
        fields = {"description": description, "color": color, "due": due, "tags": tags or []}
        return run(lambda: fiche(name, kanban.add(name, parse(board), column, title, fields)))

    @server.tool(description="Modifie une carte d'un tableau Kanban (page donnée par read_kanban) : seulement ce qui est donné "
                 f"(titre, description, couleur : {COLOR_FIELD} ; échéance AAAA-MM-JJ ; tags : la liste complète voulue, vide "
                 "pour n'en garder aucun ; couleur ou échéance vide : sans). Sa colonne et sa place ne changent pas "
                 "(move_kanban_card), ni ses checklists ni ses commentaires.", annotations=WRITE)
    def update_kanban_card(  # noqa: PLR0913 — un paramètre par champ : c'est le contrat de l'outil, lu par l'IA
        workspace: str, card: str, ctx: Context, title: str | None = None, description: str | None = None,
        color: str | None = None, due: str | None = None, tags: list[str] | None = None,
    ) -> Saved:
        name = target(ctx, workspace)
        fields = {"title": title, "description": description, "color": color, "due": due, "tags": tags}
        return run(lambda: Saved(workspace=name, page=card, version=kanban.change(name, parse(card), fields)))

    @server.tool(description="Déplace une carte d'un tableau Kanban dans une colonne (column : son titre, la sienne pour la "
                 "changer de place), à la place position (1 : en haut) ; sans position, en dernier.", annotations=WRITE)
    def move_kanban_card(workspace: str, card: str, column: str, ctx: Context, position: int | None = None) -> AiBoard:
        name = target(ctx, workspace)
        return run(lambda: kanban.move(name, parse(card), column, position))
