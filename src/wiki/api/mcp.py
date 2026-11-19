"""Serveur MCP, pour brancher le wiki sur une IA (plugin ChatGPT, Claude…) : les opérations du wiki sous forme
d'outils MCP, décrites pour une IA.

Servi en « Streamable HTTP » à /api/mcp, protégé comme le reste de l'API. La clé d'API se donne par
« Authorization: Bearer <clé> », ou, pour une IA qui ne sait pas envoyer d'en-tête, dans l'adresse :
/api/mcp/<clé>. Une clé ne donne accès qu'à son workspace.
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from starlette.routing import BaseRoute

from wiki.api.ai_models import (
    DESCRIPTION,
)
from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.ports import Clock, WorkspaceRepository
from wiki.application.imports import ImportPageAtEnd, ImportPdfAtEnd
from wiki.api.mcp_crm import register_crm_reading_tools, register_crm_writing_tools
from wiki.api.mcp_kanban import register_kanban_tools
from wiki.api.mcp_mindmaps import register_mindmap_tools
from wiki.api.mcp_pages import (
    register_editing_tools,
    register_import_tools,
    register_management_tools,
    register_reading_tools,
    register_writing_tools,
)

MCP_PATH = "/api/mcp"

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

Tableaux Kanban (pages lues avec kanban à true) : chaque carte est une page à elle, sous le tableau. Les créer avec
create_kanban, les lire avec read_kanban, et les changer carte par carte (add_kanban_card, update_kanban_card,
move_kanban_card), plutôt que de réécrire des pages. Le texte d'une carte (read_page, replace_page, append_to_page) : sa
description, puis « #### Checklist : nom » et ses cases, puis « #### Commentaires » et
« - **auteur** · AAAA-MM-JJ HH:MM · texte » : le wiki signe et date lui-même les commentaires ajoutés ; ceux des autres ne
se modifient ni ne se suppriment (refusé).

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
    day_clock: Clock = SYSTEM_CLOCK,
) -> tuple[list[BaseRoute], StreamableHTTPSessionManager]:
    """Les routes du serveur MCP, et le gestionnaire de sessions à faire tourner pendant la vie de l'application."""
    server = MCPServer(name="Wiki", instructions=INSTRUCTIONS)
    register_reading_tools(server, repository)
    register_writing_tools(server, repository)
    register_editing_tools(server, repository)
    register_management_tools(server, repository)
    register_import_tools(server, repository, import_pdf, import_page)
    register_mindmap_tools(server, repository)
    register_kanban_tools(server, repository)
    register_crm_reading_tools(server, repository, day_clock)
    register_crm_writing_tools(server, repository)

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
