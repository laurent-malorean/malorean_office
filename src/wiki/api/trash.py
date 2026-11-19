"""Routes de la corbeille : mettre une page à la corbeille, voir la corbeille, restaurer, supprimer pour de bon."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from wiki.api.errors import parse_page_id
from wiki.api.scope import key_workspace
from wiki.api.schemas import PageSummaryOut, PurgeIn, TrashEntryOut
from wiki.application.ports import WorkspaceRepository
from wiki.application.reading import OpenPage
from wiki.application.trash import DeletePage, ListTrash, PurgeTrash, RestorePage


def trash_routes(repository: WorkspaceRepository) -> APIRouter:
    router = APIRouter()
    open_page = OpenPage(repository)
    delete_page = DeletePage(repository)
    list_trash = ListTrash(repository)
    restore_page = RestorePage(repository)
    purge = PurgeTrash(repository)

    @router.delete("/api/workspaces/{workspace}/pages/{page_id:path}")
    def delete(workspace: str, page_id: str) -> TrashEntryOut:
        return TrashEntryOut.of(delete_page(workspace, parse_page_id(page_id)))

    @router.get("/api/workspaces/{workspace}/trash")
    def trash(workspace: str) -> list[TrashEntryOut]:
        return [TrashEntryOut.of(e) for e in list_trash(workspace)]

    @router.post("/api/workspaces/{workspace}/trash/purge", status_code=204)
    def purge_trash(workspace: str, body: PurgeIn, request: Request) -> None:
        # Irréversible depuis le wiki : réservé aux personnes, jamais à une IA (clé d'API).
        if key_workspace(request) is not None:
            raise HTTPException(status_code=403, detail="Suppression définitive possible seulement depuis le wiki.")
        purge(workspace, body.ids)

    @router.post("/api/workspaces/{workspace}/trash/{entry_id}/restore")
    def restore(workspace: str, entry_id: str) -> PageSummaryOut:
        page_id = restore_page(workspace, entry_id)
        return PageSummaryOut.of(open_page(workspace, page_id).page.summary)

    return router
