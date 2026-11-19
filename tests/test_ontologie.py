"""L'ontologie (docs/ontology.md) comme filet : ses noms de code existent, ses mots refusés n'apparaissent pas."""

from pathlib import Path

from tests.ontologie import code_names, missing_names, refused_words, used_refused_words

ROOT = Path(__file__).parents[1]
ONTOLOGY = (ROOT / "docs" / "ontology.md").read_text(encoding="utf-8")
SOURCES = [ROOT / "src" / "wiki", ROOT / "web"]


def test_the_names_of_the_ontology_exist_in_the_code():
    assert missing_names(ONTOLOGY, SOURCES) == []


def test_the_interface_uses_no_refused_word():
    assert used_refused_words(ONTOLOGY, ROOT / "web") == []


def test_code_names_come_from_the_code_column_only():
    text = "| **Page** | Une page. | `Page` |\n| **Lien** | Voir `Autre` ici. | — |\n"
    assert code_names(text) == ["Page"]


def test_a_name_absent_from_the_code_is_reported(tmp_path):
    (tmp_path / "a.py").write_text("class Page:\n    pass\n", encoding="utf-8")
    text = "| **Page** | x | `Page` |\n| **Lien** | x | `PageLink` |\n"
    assert missing_names(text, [tmp_path]) == ["PageLink"]


def test_refused_words_are_read_from_their_table():
    text = "### Mots refusés dans l'interface\n\n| Mot refusé | Mot du wiki |\n|---|---|\n| Contact | Personne |\n\n## 9. Suite\n| x | y |\n"
    assert refused_words(text) == {"Contact": "Personne"}


def test_a_refused_word_found_in_the_interface_is_reported(tmp_path):
    (tmp_path / "a.js").write_text('el("h1", {}, ["Mes Contacts"]);\n', encoding="utf-8")
    text = "### Mots refusés dans l'interface\n\n| Mot refusé | Mot du wiki |\n|---|---|\n| Contact | Personne |\n"
    assert used_refused_words(text, tmp_path) == ["a.js : « Contact » — dire « Personne »"]
