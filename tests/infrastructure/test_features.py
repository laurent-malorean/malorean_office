"""Fichier des fonctionnalités facultatives (fonctionnalites.toml) : absent ou muet, tout est désactivé."""

import pytest

from wiki.infrastructure.features import Features, InvalidFeatures, read_features


def test_without_the_file_everything_is_off(tmp_path):
    assert read_features(tmp_path / "fonctionnalites.toml") == Features(browser_import=False)


def test_the_browser_import_is_turned_on(tmp_path):
    path = tmp_path / "fonctionnalites.toml"
    path.write_text("# Import avec un navigateur\nimport_navigateur = true\n", encoding="utf-8")

    assert read_features(path) == Features(browser_import=True)


def test_an_unmentioned_feature_is_off(tmp_path):
    path = tmp_path / "fonctionnalites.toml"
    path.write_text("# rien d'activé\n", encoding="utf-8")

    assert read_features(path) == Features(browser_import=False)


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("import_navigateur = oui\n", "fonctionnalites.toml"),
        ('import_navigateur = "true"\n', "true ou false"),
        ("import_navigatuer = true\n", "import_navigatuer"),
    ],
)
def test_a_wrong_file_stops_the_wiki_with_a_clear_message(tmp_path, text, words):
    path = tmp_path / "fonctionnalites.toml"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(InvalidFeatures, match=words):
        read_features(path)
