"""Un fichier secret (comptes, clés d'API, sessions révoquées) s'écrit d'un seul geste : son dossier est créé, il est
lisible par son seul propriétaire, jamais à moitié écrit."""

import stat

from wiki.infrastructure.secret_file import write_private


def test_the_text_is_written_and_the_folder_created(tmp_path):
    path = tmp_path / "_SECRET" / "comptes.txt"

    write_private(path, "laurent:abc\n")

    assert path.read_text(encoding="utf-8") == "laurent:abc\n"


def test_only_its_owner_can_read_it(tmp_path):
    path = tmp_path / "cles.txt"

    write_private(path, "x\n")

    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_a_second_write_replaces_the_first_and_leaves_no_temporary_file(tmp_path):
    path = tmp_path / "cles.txt"
    write_private(path, "ancien\n")

    write_private(path, "nouveau\n")

    assert path.read_text(encoding="utf-8") == "nouveau\n"
    assert [p.name for p in tmp_path.iterdir()] == ["cles.txt"]
