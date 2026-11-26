"""Les outils MCP du CRM : entreprises, personnes et actions, une page chacune."""

from __future__ import annotations

from mcp.server.mcpserver import Context, MCPServer

from wiki.api.ai_models import (
    PageRef,
    Saved,
)
from wiki.api.ai_crm import STATUS_FIELD, AiCompany, AiCrm, AiCrmTools, AiPerson
from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.ports import Clock, WorkspaceRepository
from wiki.api.mcp_common import READ, WRITE, author, optional, fiche, parse, run, target


def register_crm_reading_tools(server: MCPServer, repository: WorkspaceRepository, day_clock: Clock = SYSTEM_CLOCK) -> None:
    """Créer un CRM, et lire un CRM, une personne, une entreprise (les retards sont comptés au jour de day_clock)."""
    crm_tools = AiCrmTools(repository, day_clock)

    @server.tool(description="Crée un CRM vide sous une page (son lien est ajouté à la fin de la page parente, ou de "
                 "la section « section »). Puis y créer entreprises et personnes.", annotations=WRITE)
    def create_crm(workspace: str, parent: str, title: str, ctx: Context, section: str | None = None) -> PageRef:
        name = target(ctx, workspace)
        return run(lambda: fiche(name, crm_tools.create_crm(name, parse(parent), title, section)))

    @server.tool(description="Lit un CRM (page dont read_page dit crm à true) : ses entreprises, ses personnes (avec "
                 "leur nombre d'actions en cours), toutes ses actions (en cours d'abord, chacune avec ses jours de retard et si elle "
                 "est à faire aujourd'hui), le nombre d'actions en cours, en retard et à faire aujourd'hui.",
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


def register_crm_writing_tools(server: MCPServer, repository: WorkspaceRepository) -> None:
    """Créer une entreprise ou une personne, changer d'entreprise, ajouter et modifier une action."""
    crm_tools = AiCrmTools(repository)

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

    @server.tool(description="Ajoute une action à un CRM (crm : sa page), avec zéro, une ou plusieurs personnes (persons : leurs pages ; "
                 "chacune entre avec son entreprise de ce moment) : un titre, une direction facultative IN (elle vient vers nous) ou OUT "
                 "(nous allons vers elle), une date (AAAA-MM-JJ, aujourd'hui par défaut), un canal (appel, "
                 "e-mail, rendez-vous, courrier, salon, réseau social, autre), une description et une couleur (rouge, orange, jaune, vert, turquoise, bleu, violet, "
                 "rose, marron, ardoise) et des tags (des mots courts, sans virgule) facultatifs. Une action "
                 f"IN naît en TODO ; une action OUT au statut donné, Done par défaut ; une action sans direction au statut "
                 f"donné, TODO par défaut ({STATUS_FIELD}) Signée par la clé.",
                 annotations=WRITE)
    def add_crm_action(  # noqa: PLR0913 — un paramètre par champ : c'est le contrat de l'outil, lu par l'IA
        workspace: str, crm: str, title: str, ctx: Context, persons: list[str] | None = None, direction: str = "",
        date: str | None = None, status: str | None = None, channel: str = "", description: str = "", color: str = "",
        tags: list[str] | None = None,
    ) -> PageRef:
        name = target(ctx, workspace)
        return run(lambda: fiche(name, crm_tools.add_action(
            name, parse(crm), author(ctx), direction=direction, title=title, date=date, status=status,
            channel=channel, description=description, color=color, tags=tags or [], persons=[parse(p) for p in persons or []],
        )))

    @server.tool(description=f"Modifie une action d'un CRM (page donnée par read_crm ou read_crm_person) : seulement "
                 f"ce qui est donné (statut : {STATUS_FIELD} titre, date, canal, description, direction, couleur, tags, persons ; direction ou couleur vide : sans sens, sans couleur ; tags : la liste "
                 "complète voulue, vide pour n'en garder aucun ; persons : la liste complète des pages des personnes voulues, vide pour n'en garder aucune : "
                 "celles qui y sont gardent leur entreprise du moment, celles qu'on ajoute entrent avec leur entreprise de ce moment). Son auteur ne change pas.", annotations=WRITE)
    def update_crm_action(  # noqa: PLR0913 — un paramètre par champ : c'est le contrat de l'outil, lu par l'IA
        workspace: str, action: str, ctx: Context, status: str | None = None, title: str | None = None,
        date: str | None = None, channel: str | None = None, description: str | None = None, direction: str | None = None,
        color: str | None = None, tags: list[str] | None = None, persons: list[str] | None = None,
    ) -> Saved:
        name = target(ctx, workspace)
        return run(lambda: Saved(workspace=name, page=action, version=crm_tools.update_action(
            name, parse(action), status=status, title=title, date=date, channel=channel, description=description,
            direction=direction, color=color, tags=tags, persons=None if persons is None else [parse(p) for p in persons],
        )))
