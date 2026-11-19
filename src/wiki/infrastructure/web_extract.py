"""Page web → Markdown, avec trafilatura : seulement le contenu principal (sans menus, publicités ni pied
de page). Léger : mesuré à ~0,4 s par page et ~80 Mo de mémoire sur un Raspberry Pi 3.

Une page construite en JavaScript n'a pas de texte dans son HTML : le résultat est vide.
"""

from __future__ import annotations

from wiki.infrastructure.pdf_transcript import nest_headings


class WebExtractor:
    def extract(self, content: bytes, url: str) -> str:
        import trafilatura  # chargé au premier import de page, pas au démarrage du wiki

        markdown = trafilatura.extract(
            content, url=url, output_format="markdown", include_links=True, include_tables=True, include_images=False
        )
        return nest_headings(markdown or "")
