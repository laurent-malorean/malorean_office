"""Routes de l'historique d'une page : ses versions, une ancienne version, la restaurer."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from wiki.api.errors import parse_page_id
from wiki.api.schemas import OldPageOut, PropertyOut, RestoreIn, SourceOut, VersionOut, block_out
from wiki.application.history import OpenVersion, PageHistory, RestoreVersion
from wiki.application.ports import History, WorkspaceRepository


def history_routes(repository: WorkspaceRepository, history: History | None) -> APIRouter:
    router = APIRouter()

    @router.get("/api/workspaces/{workspace}/history/{page_id:path}")
    def page_history(workspace: str, page_id: str) -> list[VersionOut]:
        if history is None:
            return []
        versions = PageHistory(repository, history)(workspace, parse_page_id(page_id))
        return [VersionOut(id=v.id, date=v.date, author=v.author, message=v.message) for v in versions]

    @router.get("/api/workspaces/{workspace}/versions/{version_id}/{page_id:path}", response_model_exclude_none=True)
    def old_version(workspace: str, version_id: str, page_id: str) -> OldPageOut:
        if history is None:
            raise HTTPException(status_code=404, detail="Pas d'historique.")
        page = OpenVersion(repository, history)(workspace, parse_page_id(page_id), version_id)
        return OldPageOut(
            title=page.title,
            properties=[PropertyOut.of(p) for p in page.properties],
            blocks=[block_out(b) for b in page.blocks],
        )

    @router.post("/api/workspaces/{workspace}/versions/{version_id}/restore/{page_id:path}")
    def restore_version(workspace: str, version_id: str, page_id: str, body: RestoreIn) -> SourceOut:
        if history is None:
            raise HTTPException(status_code=404, detail="Pas d'historique.")
        return SourceOut.of(RestoreVersion(repository, history)(workspace, parse_page_id(page_id), version_id, body.version))

    return router
