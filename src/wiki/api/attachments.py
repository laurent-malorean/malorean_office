"""Routes des pièces jointes : joindre un fichier à une page, l'ouvrir."""

from __future__ import annotations

import tempfile

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from wiki.api.errors import parse_page_id
from wiki.api.schemas import AttachmentOut
from wiki.application.ports import AttachmentTooLarge, WorkspaceRepository
from wiki.application.use_cases import AttachFile


def attachment_routes(repository: WorkspaceRepository, max_attachment_bytes: int) -> APIRouter:
    router = APIRouter()

    attach_file = AttachFile(repository, max_attachment_bytes)

    @router.post("/api/workspaces/{workspace}/attachments/{page_id:path}", status_code=201)
    async def attach(workspace: str, page_id: str, name: str, position: int, version: str, request: Request) -> AttachmentOut:
        """Le fichier est le corps de la requête ; reçu au fil de l'eau dans un fichier temporaire."""
        page = parse_page_id(page_id)
        declared = int(request.headers.get("content-length") or 0)
        if declared > max_attachment_bytes:
            raise AttachmentTooLarge(name)
        with tempfile.SpooledTemporaryFile(max_size=1 << 20) as content:
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > max_attachment_bytes:
                    raise AttachmentTooLarge(name)
                content.write(chunk)
            content.seek(0)
            path = await run_in_threadpool(attach_file, workspace, page, name, content, position, version)
        return AttachmentOut(path=path)

    @router.get("/api/workspaces/{workspace}/files/{path:path}")
    def open_file(workspace: str, path: str) -> FileResponse:
        file = repository.attachment_file(workspace, path)
        return FileResponse(
            file,
            content_disposition_type="inline",
            filename=file.name,
            # Un fichier piégé (page HTML, image SVG…) ne peut rien exécuter dans le wiki.
            headers={"Content-Security-Policy": "sandbox", "X-Content-Type-Options": "nosniff"},
        )

    return router
