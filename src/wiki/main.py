"""Point d'assemblage : relie l'API au stockage Markdown et lance le serveur."""

from __future__ import annotations

import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

PROJECT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_WORKSPACES_ROOT = PROJECT_DIR / "workspaces"
WEB_DIR = PROJECT_DIR / "web"
PORT = 8090


def build_app(workspaces_root: Path | None = None) -> FastAPI:
    root = workspaces_root or Path(os.environ.get("WIKI_WORKSPACES", DEFAULT_WORKSPACES_ROOT))
    web_dir = Path(os.environ.get("WIKI_WEB", WEB_DIR))
    return create_app(FileSystemWorkspaceRepository(root), web_dir=web_dir)


def run() -> None:
    uvicorn.run(build_app(), host=os.environ.get("WIKI_HOST", "127.0.0.1"), port=PORT)
