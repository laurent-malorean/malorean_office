"""Page web → Markdown : seulement le contenu principal, sans menus, publicités ni pied de page."""

from wiki.infrastructure.web_extract import WebExtractor

ARTICLE = """<!doctype html><html><head><meta charset="utf-8"><title>DDD vite fait</title></head><body>
<nav><a href="/">Accueil</a> <a href="/blog">Blog</a> <a href="/contact">Contact</a></nav>
<div class="pub">Achetez maintenant, promotion exceptionnelle !</div>
<article>
<h1>Le Domain-Driven Design</h1>
<p>Le Domain-Driven Design place le métier au centre de la conception du logiciel. Il propose un langage
commun entre les experts du domaine et les développeurs, et découpe le système en contextes délimités.</p>
<h2>Les agrégats</h2>
<p>Un agrégat regroupe des objets qui changent ensemble et protège leurs règles. On n'y accède que par sa
racine, ce qui garde le modèle cohérent même quand plusieurs personnes le modifient en même temps.</p>
<ul><li>Entités</li><li>Objets valeur</li></ul>
</article>
<footer>© 2026 Mon site — Mentions légales — Plan du site</footer>
</body></html>""".encode()

SHELL_JS = b"""<!doctype html><html><head><title>App</title><script src="/app.js"></script></head>
<body><div id="root"></div></body></html>"""


def test_the_main_content_becomes_markdown_without_the_rest():
    markdown = WebExtractor().extract(ARTICLE, "https://exemple.org/ddd")

    assert "place le métier au centre" in markdown
    assert "Les agrégats" in markdown
    assert "Entités" in markdown
    for noise in ("Achetez maintenant", "Mentions légales", "Contact"):
        assert noise not in markdown


def test_headings_move_under_the_transcript_section():
    markdown = WebExtractor().extract(ARTICLE, "https://exemple.org/ddd")

    assert "### Les agrégats" in markdown or "#### Les agrégats" in markdown
    assert "\n## " not in "\n" + markdown and not markdown.startswith("# ")


def test_a_page_built_in_javascript_gives_nothing():
    assert WebExtractor().extract(SHELL_JS, "https://exemple.org/app").strip() == ""
