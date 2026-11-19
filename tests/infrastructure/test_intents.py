"""Le journal des gestes en cours d'un workspace : un geste qui écrit plusieurs fichiers y est noté avant, effacé
après ; noté, il survit à un arrêt du wiki (hors du wiki et de son historique)."""

from pathlib import Path

from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository


def repo(root: Path) -> FileSystemWorkspaceRepository:
    return FileSystemWorkspaceRepository(root)


def test_an_intent_is_noted_survives_a_restart_then_is_cleared(tmp_path):
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")

    first = repo(tmp_path).note_intent("doc", {"geste": "supprimer-entreprise", "entreprise": "accueil/crm/entreprises/acme"})
    repo(tmp_path).note_intent("doc", {"geste": "autre"})

    pending = repo(tmp_path).pending_intents("doc")
    assert [intent for _, intent in pending] == [
        {"geste": "supprimer-entreprise", "entreprise": "accueil/crm/entreprises/acme"}, {"geste": "autre"},
    ]
    assert not (tmp_path / "doc/wiki/.intentions-en-cours.json").exists()  # hors du wiki

    repo(tmp_path).clear_intent("doc", first)
    assert [intent for _, intent in repo(tmp_path).pending_intents("doc")] == [{"geste": "autre"}]


def test_no_intent_no_journal(tmp_path):
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")

    assert repo(tmp_path).pending_intents("doc") == []
