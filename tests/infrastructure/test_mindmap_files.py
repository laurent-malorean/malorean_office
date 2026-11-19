"""MindMapping, l'autre outil d'un workspace : sa page est workspaces/<ws>/mindmapping/<nom du workspace en kebab-case>.md."""

from pathlib import Path

from wiki.infrastructure.markdown_fs.mindmap import FileMindMaps


def test_the_page_of_the_mindmapping_is_named_after_the_workspace_in_kebab_case(tmp_path: Path):
    (tmp_path / "LDE-CONTEXT/mindmapping").mkdir(parents=True)
    (tmp_path / "LDE-CONTEXT/mindmapping/lde-context.md").write_text(
        "---\ntitle: Carte de LDE\n---\n# Idées\n\n- Une branche\n", encoding="utf-8"
    )

    page = FileMindMaps(tmp_path).read("LDE-CONTEXT")

    assert page.title == "Carte de LDE"
    assert page.block_sources == ("# Idées", "- Une branche")


def test_without_its_page_the_mindmapping_is_empty(tmp_path: Path):
    (tmp_path / "LDE-CONTEXT/wiki").mkdir(parents=True)

    assert FileMindMaps(tmp_path).read("LDE-CONTEXT") is None
    assert FileMindMaps(tmp_path).location("LDE-CONTEXT") == "LDE-CONTEXT/mindmapping/lde-context.md"
