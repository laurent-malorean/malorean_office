"""Pages modifiées sur le disque (par le wiki, à la main ou dans Obsidian) : signalées au fur et à mesure."""

import asyncio
from pathlib import Path

import pytest

from wiki.application.ports import PageChange
from wiki.domain.model import PageId
from wiki.infrastructure.page_changes import FilePageChanges


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki/accueil").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")
    return tmp_path


async def first_changes(root: Path, action, count: int = 1, until: PageChange | None = None) -> list[PageChange]:
    """Les premiers changements signalés après l'action ; avec until, tous jusqu'à celui-là (sous macOS, la création
    des pages du test peut encore être signalée juste après le début de la surveillance)."""
    feed = FilePageChanges(root)
    seen: list[PageChange] = []

    async def collect():
        async for change in feed.changes():
            seen.append(change)
            if (until is None and len(seen) >= count) or change == until:
                return

    task = asyncio.create_task(collect())
    await asyncio.sleep(0.5)  # la surveillance démarre
    action()
    await asyncio.wait_for(task, timeout=10)
    return seen


def test_a_modified_page_is_signalled(root):
    def edit():
        (root / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nNouveau.\n", encoding="utf-8")

    assert asyncio.run(first_changes(root, edit)) == [PageChange("doc", PageId.parse("accueil"))]


def test_a_new_page_is_signalled(root):
    def create():
        (root / "doc/wiki/accueil/neuve.md").write_text("x", encoding="utf-8")

    new_page = PageChange("doc", PageId.parse("accueil/neuve"))

    assert asyncio.run(first_changes(root, create, until=new_page))[-1] == new_page


def test_other_files_are_not_pages(root):
    def touch_others_then_a_page():
        (root / "doc/wiki/accueil/rapport.pdf").write_bytes(b"%PDF")
        (root / "doc/wiki/.corbeille").mkdir()
        (root / "doc/wiki/.corbeille/x.md").write_text("x", encoding="utf-8")
        (root / "doc/wiki/accueil/.brouillon.md.tmp").write_text("x", encoding="utf-8")
        (root / "doc/autre-outil").mkdir()
        (root / "doc/autre-outil/note.md").write_text("x", encoding="utf-8")  # un autre outil du workspace
        (root / "doc/wiki/accueil.md").write_text("fin", encoding="utf-8")

    assert asyncio.run(first_changes(root, touch_others_then_a_page)) == [PageChange("doc", PageId.parse("accueil"))]
