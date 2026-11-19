"""Une version est enregistrée quand les pages d'un workspace restent calmes un instant, au nom de qui les a
modifiées : chaque écriture du wiki dit son auteur ; un changement vu seulement sur le disque est « hors du wiki »."""

import asyncio


from wiki.application.history import OUTSIDE_THE_WIKI, VersionRecorder
from wiki.application.ports import PageChange
from wiki.domain.model import PageId


class History:
    def __init__(self):
        self.records = []

    def record(self, workspace, author, message, pages=None):
        self.records.append((workspace, author, message))
        self.pages = pages
        return "v"


def change(workspace, page, author=None):
    return PageChange(workspace, PageId.parse(page) if page else None, author)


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
    history = History()

    asyncio.run(feed(VersionRecorder(history, calm=0.1), [change("doc", "accueil", "laurent"), change("doc", "accueil/a", "laurent")]))

    assert history.records == [("doc", "laurent", "Modifié : accueil, accueil/a")]
    assert history.pages == [PageId.parse("accueil"), PageId.parse("accueil/a")]  # seuls fichiers à vérifier


def test_two_people_writing_at_the_same_time_each_get_their_version():
    history = History()

    asyncio.run(feed(VersionRecorder(history, calm=0.1), [
        change("doc", "accueil", "laurent"), change("doc", "accueil/a", "marie"), change("doc", "accueil", "laurent"),
    ]))

    assert sorted(history.records) == [("doc", "laurent", "Modifié : accueil"), ("doc", "marie", "Modifié : accueil/a")]


def test_a_page_written_by_the_wiki_and_then_seen_on_the_disk_is_counted_once():
    history = History()

    asyncio.run(feed(VersionRecorder(history, calm=0.1), [change("doc", "accueil", "laurent"), change("doc", "accueil")]))

    assert history.records == [("doc", "laurent", "Modifié : accueil")]


def test_a_change_from_outside_the_wiki_is_signed_as_such():
    history = History()

    asyncio.run(feed(VersionRecorder(history, calm=0.1), [change("doc", "accueil")]))

    assert history.records == [("doc", OUTSIDE_THE_WIKI, "Modifié : accueil")]


def test_a_change_to_many_pages_records_the_whole_workspace():
    """Déplacer ou mettre à la corbeille touche une page, ses sous-pages et les liens d'autres pages."""
    history = History()

    asyncio.run(feed(VersionRecorder(history, calm=0.1), [change("doc", "accueil/a", "laurent"), change("doc", None, "laurent")]))

    assert history.records == [("doc", "laurent", "Modifié : plusieurs pages")]
    assert history.pages is None


def test_changes_apart_make_separate_versions_and_workspaces_are_separate():
    history = History()

    asyncio.run(feed(VersionRecorder(history, calm=0.1), [
        change("doc", "accueil", "laurent"), 0.3, change("doc", "accueil"), change("notes", "index"),
    ], then_wait=0.5))

    assert history.records[0] == ("doc", "laurent", "Modifié : accueil")
    # Les deux suivantes arrivent en même temps, dans deux workspaces : leur ordre n'importe pas.
    assert sorted(history.records[1:]) == [
        ("doc", OUTSIDE_THE_WIKI, "Modifié : accueil"),
        ("notes", OUTSIDE_THE_WIKI, "Modifié : index"),
    ]
