"""Une version est enregistrée quand les pages d'un workspace restent calmes un instant, au nom de qui les a
modifiées par le wiki (sinon « hors du wiki »)."""

import asyncio

import pytest

from wiki.application.history import OUTSIDE_THE_WIKI, Authors, VersionRecorder
from wiki.application.ports import PageChange
from wiki.domain.model import PageId


class History:
    def __init__(self):
        self.records = []

    def record(self, workspace, author, message, pages=None):
        self.records.append((workspace, author, message))
        self.pages = pages
        return "v"


def change(workspace, page):
    return PageChange(workspace, PageId.parse(page))


async def feed(recorder, changes, then_wait=0.3):
    queue: asyncio.Queue = asyncio.Queue()
    task = asyncio.create_task(recorder.run(queue))
    for item in changes:
        if isinstance(item, float):
            await asyncio.sleep(item)
        else:
            queue.put_nowait(item)
    await asyncio.sleep(then_wait)
    task.cancel()


def test_changes_close_together_make_one_version_signed_by_their_author():
    history, authors = History(), Authors()
    authors.note("doc", "laurent")

    asyncio.run(feed(VersionRecorder(history, authors, calm=0.1), [change("doc", "accueil"), change("doc", "accueil/a")]))

    assert history.records == [("doc", "laurent", "Modifié : accueil, accueil/a")]
    assert history.pages == [PageId.parse("accueil"), PageId.parse("accueil/a")]  # seuls fichiers à vérifier


def test_a_change_from_outside_the_wiki_is_signed_as_such():
    history = History()

    asyncio.run(feed(VersionRecorder(history, Authors(), calm=0.1), [change("doc", "accueil")]))

    assert history.records == [("doc", OUTSIDE_THE_WIKI, "Modifié : accueil")]


def test_changes_apart_make_separate_versions_and_workspaces_are_separate():
    history, authors = History(), Authors()
    authors.note("doc", "laurent")

    asyncio.run(feed(VersionRecorder(history, authors, calm=0.1), [
        change("doc", "accueil"), 0.3, change("doc", "accueil"), change("notes", "index"),
    ], then_wait=0.5))

    assert history.records[0] == ("doc", "laurent", "Modifié : accueil")
    # Les deux suivantes arrivent en même temps, dans deux workspaces : leur ordre n'importe pas.
    assert sorted(history.records[1:]) == [
        ("doc", OUTSIDE_THE_WIKI, "Modifié : accueil"),
        ("notes", OUTSIDE_THE_WIKI, "Modifié : index"),
    ]


def test_an_author_is_only_remembered_for_a_short_while():
    now = [100.0]
    authors = Authors(clock=lambda: now[0], memory=30)
    authors.note("doc", "laurent")

    now[0] += 31

    assert authors.take("doc") == OUTSIDE_THE_WIKI


def test_a_long_list_of_pages_is_summarised():
    history = History()
    changes = [change("doc", f"accueil/p{n}") for n in range(8)]

    asyncio.run(feed(VersionRecorder(history, Authors(), calm=0.1), changes))

    assert history.records[0][2].startswith("Modifié : 8 pages")
