"""Cartes mentales : créer une carte avec « /mindmapping », puis la construire sur sa surface (racines, enfants,
frères, modification, suppression, déplacement d'un nœud, déplacement de la vue, zoom)."""

import re

from playwright.sync_api import expect

FILE = "accueil/glossaire-metier/lancement.md"


def new_mindmap(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click(".blocks-end")
    page.keyboard.type("/mindmapping")
    page.keyboard.press("Enter")
    page.get_by_label("Nom de la carte mentale").fill("Lancement")
    page.keyboard.press("Enter")
    expect(page.locator("h1")).to_have_text("Lancement")
    return page


def add_root(page, x, y, text):
    page.locator(".mindmap").dblclick(position={"x": x, "y": y})
    page.locator(".mindmap-input").fill(text)
    page.keyboard.press("Enter")
    expect(page.locator(".mindmap-node", has_text=text)).to_be_visible()


def saved(wiki, expected):
    """Attend que la liste du fichier de la carte soit ce Markdown (l'enregistrement suit chaque changement)."""
    for _ in range(50):
        if body_of(wiki) == expected:
            return
        wiki.page.wait_for_timeout(100)
    assert body_of(wiki) == expected


def body_of(wiki):
    """Le fichier de la carte sans son en-tête ni la ligne « # Lancement » écrite à sa création."""
    return wiki.fichier(FILE).split("---\n", 2)[2].removeprefix("# Lancement\n\n")


def test_mindmapping_creates_a_mindmap_under_the_page_with_its_link(wiki):
    page = new_mindmap(wiki)

    assert "type: mindmapping" in wiki.fichier(FILE)
    assert wiki.fichier(FILE).endswith("---\n# Lancement\n\n") and "title:" not in wiki.fichier(FILE)
    expect(page.locator(".mindmap")).to_be_visible()
    expect(page.locator(".mindmap-empty")).to_contain_text("Double-cliquez")
    assert "[Lancement](glossaire-metier/lancement.md)" in wiki.fichier("accueil/glossaire-metier.md")


def test_roots_children_and_siblings_are_added_with_the_keyboard(wiki):
    page = new_mindmap(wiki)

    add_root(page, 150, 120, "Objectifs")
    page.keyboard.press("Tab")
    page.locator(".mindmap-input").fill("Clients")
    page.keyboard.press("Enter")
    page.keyboard.press("Enter")  # un frère de « Clients »
    page.locator(".mindmap-input").fill("Partenaires")
    page.keyboard.press("Enter")
    add_root(page, 150, 420, "Risques")

    saved(wiki, "- Objectifs\n  - Clients\n  - Partenaires\n- Risques\n")
    expect(page.locator(".mindmap-empty")).to_be_hidden()
    assert re.search(r"racines: \[\{x: -?\d+(\.\d)?, y: -?\d+(\.\d)?\}, \{x: -?\d+(\.\d)?, y: -?\d+(\.\d)?\}\]", wiki.fichier(FILE))
    expect(page.locator(".mindmap-links path")).to_have_count(2)


def test_a_node_is_renamed_and_deleted_with_its_branch(wiki):
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    page.keyboard.press("Tab")
    page.locator(".mindmap-input").fill("Clients")
    page.keyboard.press("Enter")

    page.locator(".mindmap-node", has_text="Clients").dblclick()
    page.locator(".mindmap-input").fill("Clients pro")
    page.keyboard.press("Enter")
    saved(wiki, "- Objectifs\n  - Clients pro\n")

    page.locator(".mindmap-node", has_text="Objectifs").click()
    page.keyboard.press("Delete")
    page.locator("dialog.confirm[open]").get_by_role("button", name="Supprimer").click()
    saved(wiki, "")
    expect(page.locator(".mindmap-node")).to_have_count(0)


def test_escape_cancels_a_new_node(wiki):
    page = new_mindmap(wiki)

    page.locator(".mindmap").dblclick(position={"x": 200, "y": 200})
    page.keyboard.press("Escape")

    expect(page.locator(".mindmap-node")).to_have_count(0)


def box_of(page, text):
    """La place d'un nœud à l'écran ; la carte peut être en train de se redessiner (après une relecture) : on attend."""
    for _ in range(50):
        box = page.locator(".mindmap-node", has_text=text).bounding_box()
        if box:
            return box
        page.wait_for_timeout(50)
    raise AssertionError(f"nœud introuvable à l'écran : {text}")


def drag(page, source, target_box_center=None, to=None):
    box = box_of(page, source)
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    if target_box_center:
        target = box_of(page, target_box_center)
        x, y = target["x"] + target["width"] / 2, target["y"] + target["height"] / 2
    else:
        x, y = to
    page.mouse.move(x, y, steps=8)
    page.mouse.up()


def test_a_node_is_dragged_under_another_parent_or_out_as_a_root(wiki):
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    add_root(page, 150, 420, "Risques")

    drag(page, "Risques", target_box_center="Objectifs")
    saved(wiki, "- Objectifs\n  - Risques\n")

    drag(page, "Risques", to=(500, 450))
    saved(wiki, "- Objectifs\n- Risques\n")


def test_a_node_cannot_be_dragged_into_its_own_branch(wiki):
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    page.keyboard.press("Tab")
    page.locator(".mindmap-input").fill("Clients")
    page.keyboard.press("Enter")
    expect(page.locator(".mindmap-node", has_text="Clients")).to_be_visible()  # affiché une fois relu

    drag(page, "Objectifs", target_box_center="Clients")

    saved(wiki, "- Objectifs\n  - Clients\n")


def transform(page):
    return page.locator(".mindmap-world").evaluate("world => world.style.transform")


def test_zoom_and_move_the_view(wiki):
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    start = transform(page)

    page.get_by_role("button", name="Zoom avant").click()
    zoomed = transform(page)
    page.get_by_role("button", name="Zoom arrière").click()
    page.get_by_role("button", name="Zoom arrière").click()
    page.get_by_role("button", name="Tout afficher").click()
    page.mouse.move(600, 500)
    page.mouse.down()
    page.mouse.move(700, 560, steps=5)
    page.mouse.up()

    assert "scale(1.2)" in zoomed and zoomed != start
    assert transform(page) not in (start, zoomed)
    saved(wiki, "- Objectifs\n")  # déplacer la vue ne change pas la carte


def test_a_mindmap_takes_the_whole_width_of_the_screen(wiki):
    page = wiki.page
    page.set_viewport_size({"width": 1600, "height": 800})
    new_mindmap(wiki)

    main = page.locator(".main").bounding_box()
    surface = page.locator(".mindmap").bounding_box()
    assert surface["width"] > main["width"] - 100

    wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    assert page.locator("#content").bounding_box()["width"] <= 760  # une page ordinaire garde sa largeur de lecture


def test_nodes_of_the_same_level_have_the_same_width_and_are_aligned(wiki):
    wiki.ecrire(FILE, "---\ntitle: Lancement\ntype: mindmapping\nracines: [{x: 40, y: 40}]\n---\n"
                "- Racine\n  - Court\n    - A\n    - Un petit-enfant plus long\n  - Un enfant bien plus long que l'autre\n    - B\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Lancement](glossaire-metier/lancement.md)\n")
    page = wiki.ouvrir("accueil/glossaire-metier/lancement", "Lancement")

    def boxes(*texts):
        return [page.locator(".mindmap-node").filter(has=page.get_by_text(t, exact=True)).bounding_box() for t in texts]

    for level in (boxes("Court", "Un enfant bien plus long que l'autre"), boxes("A", "Un petit-enfant plus long", "B")):
        assert len({round(b["width"]) for b in level}) == 1  # même largeur
        assert len({round(b["x"]) for b in level}) == 1  # même colonne


def test_the_size_of_a_node_depends_on_its_level(wiki):
    wiki.ecrire(FILE, "---\ntitle: Lancement\ntype: mindmapping\nracines: [{x: 40, y: 40}]\n---\n"
                "- Niveau un\n  - Niveau deux\n    - Niveau trois\n      - Niveau quatre\n        - Niveau cinq\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Lancement](glossaire-metier/lancement.md)\n")
    page = wiki.ouvrir("accueil/glossaire-metier/lancement", "Lancement")

    def size(text):
        return page.locator(".mindmap-node", has_text=text).evaluate("node => parseFloat(getComputedStyle(node).fontSize)")

    base = size("Niveau deux")
    assert [round(size(t) / base, 2) for t in ("Niveau un", "Niveau trois", "Niveau quatre", "Niveau cinq")] == [1.2, 0.8, 0.64, 0.64]


def test_a_node_is_at_least_ten_characters_wide(wiki):
    wiki.ecrire(FILE, "---\ntitle: Lancement\ntype: mindmapping\nracines: [{x: 40, y: 40}, {x: 40, y: 200}]\n---\n"
                "- A\n- 0000000000\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Lancement](glossaire-metier/lancement.md)\n")
    page = wiki.ouvrir("accueil/glossaire-metier/lancement", "Lancement")

    short = page.locator(".mindmap-node").filter(has=page.get_by_text("A", exact=True)).bounding_box()["width"]
    ten = page.locator(".mindmap-node", has_text="0000000000").bounding_box()["width"]

    assert abs(short - ten) <= 1


def test_the_border_of_a_root_is_three_times_thicker(wiki):
    wiki.ecrire(FILE, "---\ntitle: Lancement\ntype: mindmapping\nracines: [{x: 40, y: 40}]\n---\n- Racine\n  - Enfant\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Lancement](glossaire-metier/lancement.md)\n")
    page = wiki.ouvrir("accueil/glossaire-metier/lancement", "Lancement")

    def border(text):
        return page.locator(".mindmap-node", has_text=text).evaluate("node => parseFloat(getComputedStyle(node).borderTopWidth)")

    assert border("Racine") == 3 * border("Enfant")


def test_shift_enter_adds_a_note_with_bullets_under_the_title(wiki):
    page = new_mindmap(wiki)

    page.locator(".mindmap").dblclick(position={"x": 150, "y": 120})
    page.keyboard.type("Objectifs")
    page.keyboard.press("Shift+Enter")
    page.keyboard.type("- Gagner **10** clients")
    page.keyboard.press("Shift+Enter")
    page.keyboard.type("- Avant juin")
    page.keyboard.press("Enter")

    saved(wiki, "- Objectifs\n  > - Gagner **10** clients\n  > - Avant juin\n")
    node = page.locator(".mindmap-node", has_text="Objectifs")
    expect(node.locator(".mindmap-title")).to_have_text("Objectifs")
    expect(node.locator(".mindmap-note li")).to_have_text(["Gagner 10 clients", "Avant juin"])
    expect(node.locator(".mindmap-note strong")).to_have_text("10")

    node.dblclick()  # la note revient dans la saisie, sous le titre
    expect(page.locator(".mindmap-input")).to_have_value("Objectifs\n- Gagner **10** clients\n- Avant juin")


def test_right_click_colors_a_node_and_offers_the_other_actions(wiki):
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    node = page.locator(".mindmap-node", has_text="Objectifs")

    node.click(button="right")
    menu = page.get_by_role("menu", name="Nœud")
    expect(menu.get_by_role("menuitem")).to_have_text(
        ["Rouge", "Orange", "Jaune", "Vert", "Turquoise", "Bleu", "Violet", "Rose", "Marron", "Ardoise", "Sans couleur",
         "Ajouter un enfant", "Ajouter un frère", "Modifier", "Supprimer"]
    )
    menu.get_by_role("menuitem", name="Vert").click()

    expect(menu).to_be_hidden()
    expect(node).to_have_class(re.compile("color-vert"))
    saved(wiki, "- Objectifs <!-- couleur: vert -->\n")

    node.click(button="right")
    page.get_by_role("menuitem", name="Ajouter un enfant").click()
    page.locator(".mindmap-input").fill("Clients")
    page.keyboard.press("Enter")
    saved(wiki, "- Objectifs <!-- couleur: vert -->\n  - Clients\n")
    expect(page.locator(".mindmap-node", has_text="Clients")).not_to_have_class(re.compile("color-"))  # seul le nœud choisi

    node.click(button="right")
    page.get_by_role("menuitem", name="Sans couleur").click()
    saved(wiki, "- Objectifs\n  - Clients\n")

    node.click(button="right")
    page.keyboard.press("Escape")
    expect(page.get_by_role("menu", name="Nœud")).to_be_hidden()


def test_a_long_press_opens_the_node_menu_on_a_touch_screen(wiki):
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    node = page.locator(".mindmap-node", has_text="Objectifs")
    box = node.bounding_box()
    touch = {"pointerType": "touch", "pointerId": 7, "isPrimary": True, "button": 0, "bubbles": True,
             "clientX": box["x"] + 10, "clientY": box["y"] + 10}

    node.dispatch_event("pointerdown", touch)
    page.wait_for_timeout(700)
    node.dispatch_event("pointerup", touch)

    expect(page.get_by_role("menu", name="Nœud")).to_be_visible()
    page.get_by_role("menuitem", name="Turquoise").click()
    saved(wiki, "- Objectifs <!-- couleur: turquoise -->\n")


def channels(css: str) -> list[float]:
    """Les trois canaux (0 à 255) d'une couleur calculée par le navigateur, qu'elle soit « rgb(…) » ou « color(srgb …) »."""
    numbers = [float(n) for n in re.findall(r"[\d.]+", css.split("/")[0])][:3]
    return [n * 255 for n in numbers] if css.startswith("color(") else numbers


def test_a_colored_node_has_the_palette_color_border_and_an_18_percent_background_in_both_themes(wiki):
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    node = page.locator(".mindmap-node", has_text="Objectifs")
    node.click(button="right")
    page.get_by_role("menuitem", name="Vert").click()  # #22a447

    for scheme, background in (("light", 255), ("dark", 0x19)):
        page.emulate_media(color_scheme=scheme)
        border = channels(node.evaluate("e => getComputedStyle(e).borderTopColor"))
        fill = channels(node.evaluate("e => getComputedStyle(e).backgroundColor"))
        assert border == [0x22, 0xA4, 0x47]
        assert all(abs(got - (0.18 * color + 0.82 * background)) < 2 for got, color in zip(fill, border))


def test_a_short_touch_does_not_open_the_menu(wiki):
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    node = page.locator(".mindmap-node", has_text="Objectifs")
    box = node.bounding_box()
    touch = {"pointerType": "touch", "pointerId": 7, "isPrimary": True, "button": 0, "bubbles": True,
             "clientX": box["x"] + 10, "clientY": box["y"] + 10}

    node.dispatch_event("pointerdown", touch)
    node.dispatch_event("pointerup", touch)
    page.wait_for_timeout(700)

    expect(page.get_by_role("menu", name="Nœud")).to_be_hidden()


def open_map(wiki, body):
    wiki.ecrire(FILE, "---\ntitle: Lancement\ntype: mindmapping\nracines: [{x: 40, y: 40}]\n---\n" + body)
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Lancement](glossaire-metier/lancement.md)\n")
    page = wiki.ouvrir("accueil/glossaire-metier/lancement", "Lancement")
    scale = float(re.search(r"scale\(([\d.]+)\)", page.locator(".mindmap-world").evaluate("w => w.style.transform"))[1])
    return page, scale


def box(page, text):
    return page.locator(".mindmap-node").filter(has=page.get_by_text(text, exact=True)).bounding_box()


def center(b):
    return b["y"] + b["height"] / 2


def test_the_gap_between_two_columns_grows_with_the_height_the_links_cover(wiki):
    note = "\n".join(f"      > Ligne {i} de la note." for i in range(4))
    children = "".join(f"  - Enfant {i}\n{note}\n" for i in range(5))
    page, scale = open_map(wiki, "- Racine\n" + children)

    parent = box(page, "Racine")
    kids = [box(page, f"Enfant {i}") for i in range(5)]
    gap = (kids[0]["x"] - (parent["x"] + parent["width"])) / scale
    farthest = max(abs(center(k) - center(parent)) for k in kids) / scale

    assert 48 < gap < 200
    assert abs(gap - 0.3 * farthest) < 2


def test_a_small_map_keeps_the_usual_gap_between_columns(wiki):
    page, scale = open_map(wiki, "- Racine\n  - A\n  - B\n")

    parent, child = box(page, "Racine"), box(page, "A")

    assert abs((child["x"] - (parent["x"] + parent["width"])) / scale - 48) < 1


def test_siblings_with_a_note_are_set_further_apart(wiki):
    page, scale = open_map(wiki, "- Racine\n  - A\n  - B\n  - C\n    > Une note.\n  - D\n")

    a, b, c, d = (box(page, t) for t in "ABCD")

    assert abs((b["y"] - (a["y"] + a["height"])) / scale - 12) < 1  # sans note
    assert abs((c["y"] - (b["y"] + b["height"])) / scale - 20) < 1  # C a une note
    assert abs((d["y"] - (c["y"] + c["height"])) / scale - 20) < 1


def test_a_tall_node_is_widened_until_two_and_a_half_times_as_wide_as_high(wiki):
    long = "Une note faite d'un long paragraphe qui, à la largeur ordinaire, occuperait de nombreuses lignes " * 8
    page, scale = open_map(wiki, f"- Racine\n  - Long\n    > {long}\n  - Court\n")

    tall, short = box(page, "Long"), box(page, "Court")

    assert tall["width"] / tall["height"] >= 2.5
    assert tall["width"] / scale <= 800
    assert short["width"] == tall["width"]  # même niveau, même largeur


def test_a_note_of_short_bullets_is_not_widened_for_nothing(wiki):
    bullets = "".join(f"    > - Point {i}\n" for i in range(12))
    page, scale = open_map(wiki, f"- Racine\n  - Liste\n{bullets}")

    node = box(page, "Liste")

    assert node["width"] / scale < 400  # élargir ne réduirait pas sa hauteur : il garde une largeur ordinaire


def test_a_huge_note_stops_at_800_pixels(wiki):
    huge = "Un texte vraiment très long, répété encore et encore pour remplir la note. " * 60
    page, scale = open_map(wiki, f"- Racine\n  - Énorme\n    > {huge}\n")

    assert abs(box(page, "Énorme")["width"] / scale - 800) < 1


def drop_on_edge(page, source, target, edge):
    """Glisse source sur le bord haut (« haut ») ou bas (« bas ») de target."""
    start, end = box(page, source), box(page, target)
    page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    page.mouse.down()
    y = end["y"] + end["height"] * (0.1 if edge == "haut" else 0.9)
    page.mouse.move(end["x"] + end["width"] / 2, y, steps=8)
    page.mouse.up()


def test_a_node_dropped_on_the_top_or_bottom_edge_of_a_sibling_is_reordered(wiki):
    open_map(wiki, "- Racine\n  - B\n  - C\n  - D\n    - D1\n")
    page = wiki.page

    drop_on_edge(page, "D", "B", "haut")
    saved(wiki, "- Racine\n  - D\n    - D1\n  - B\n  - C\n")

    drop_on_edge(page, "B", "C", "bas")
    saved(wiki, "- Racine\n  - D\n    - D1\n  - C\n  - B\n")


def test_a_node_dropped_on_the_edge_of_a_node_elsewhere_joins_its_siblings(wiki):
    open_map(wiki, "- Racine\n  - A\n    - A1\n    - A2\n  - B\n")
    page = wiki.page

    drop_on_edge(page, "B", "A2", "haut")

    saved(wiki, "- Racine\n  - A\n    - A1\n    - B\n    - A2\n")


def test_a_node_dragged_out_as_a_root_keeps_its_note_and_color(wiki):
    open_map(wiki, "- Racine\n  - Idée <!-- couleur: rouge -->\n    > Sa note.\n")
    page = wiki.page
    start = box(page, "Idée")
    surface = page.locator(".mindmap").bounding_box()

    page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    page.mouse.down()
    page.mouse.move(surface["x"] + 120, surface["y"] + surface["height"] - 60, steps=8)
    page.mouse.up()

    saved(wiki, "- Racine\n- Idée <!-- couleur: rouge -->\n  > Sa note.\n")


def test_the_title_of_a_node_shows_its_formatting_and_its_links_lead_to_pages(wiki):
    page, _ = open_map(wiki, "- Voir **le glossaire** : [Glossaire](../glossaire-metier.md)\n")
    node = page.locator(".mindmap-node").first

    expect(node.locator(".mindmap-title strong")).to_have_text("le glossaire")
    expect(node.locator(".mindmap-title a")).to_have_text("Glossaire")

    node.locator(".mindmap-title a").click()

    expect(page.locator("h1")).to_have_text("Glossaire métier")


HEADER = "---\ntitle: Lancement\ntype: mindmapping\nracines: [{x: 40, y: 40}]\n---\n"


def test_an_open_mindmap_updates_when_it_changes_elsewhere(wiki):
    page, _ = open_map(wiki, "- Objectifs\n")
    page.wait_for_timeout(800)  # connexion établie

    wiki.ecrire(FILE, HEADER + "- Objectifs\n  - Ajouté par une IA\n")

    expect(page.locator(".mindmap-node", has_text="Ajouté par une IA")).to_be_visible(timeout=8000)


def test_a_change_elsewhere_does_not_interrupt_typing(wiki):
    page, _ = open_map(wiki, "- Objectifs\n")
    page.wait_for_timeout(800)
    page.locator(".mindmap-node", has_text="Objectifs").dblclick()
    page.locator(".mindmap-input").fill("Objectifs en cours")

    wiki.ecrire(FILE, HEADER + "- Objectifs\n  - Ajouté par une IA\n")
    page.wait_for_timeout(1500)

    expect(page.locator(".mindmap-input")).to_have_value("Objectifs en cours")
    page.keyboard.press("Enter")
    expect(page.locator(".mindmap-node", has_text="Ajouté par une IA")).to_be_visible(timeout=8000)
    saved(wiki, "- Objectifs en cours\n  - Ajouté par une IA\n")  # les deux changements sont gardés


def test_ctrl_z_undoes_the_last_changes_one_after_the_other(wiki):
    page, _ = open_map(wiki, "- Objectifs\n  - Clients\n")
    page.locator(".mindmap-node", has_text="Clients").click()
    page.keyboard.press("Delete")
    saved(wiki, "- Objectifs\n")
    page.locator(".mindmap-node", has_text="Objectifs").click(button="right")
    page.get_by_role("menuitem", name="Rouge").click()
    saved(wiki, "- Objectifs <!-- couleur: rouge -->\n")

    page.keyboard.press("ControlOrMeta+z")
    saved(wiki, "- Objectifs\n")
    page.keyboard.press("ControlOrMeta+z")
    saved(wiki, "- Objectifs\n  - Clients\n")
    expect(page.locator(".mindmap-node", has_text="Clients")).to_be_visible()


def test_ctrl_z_while_typing_only_undoes_the_typing(wiki):
    page, _ = open_map(wiki, "- Objectifs\n")
    page.locator(".mindmap-node", has_text="Objectifs").dblclick()
    page.keyboard.type(" en cours")

    page.keyboard.press("ControlOrMeta+z")

    expect(page.locator(".mindmap-input")).to_be_visible()  # le champ reste ouvert : l'annulation est celle du texte
    saved(wiki, "- Objectifs\n")


def test_a_branch_folds_and_unfolds_and_stays_folded(wiki):
    page, _ = open_map(wiki, "- Racine\n  - A\n    - A1\n    - A2\n      - A21\n  - B\n")
    before = wiki.fichier(FILE)
    a = page.locator(".mindmap-node").filter(has=page.get_by_text("A", exact=True))

    a.get_by_role("button", name="Replier la branche").click()

    expect(page.locator(".mindmap-node", has_text="A1")).to_have_count(0)
    expect(a.get_by_role("button", name="Déplier la branche")).to_have_text("+3")
    expect(page.locator(".mindmap-links path")).to_have_count(2)  # Racine → A, Racine → B
    page.reload()
    expect(page.locator(".mindmap-node", has_text="A1")).to_have_count(0)  # retenu d'une visite à l'autre

    page.locator(".mindmap-node").filter(has=page.get_by_text("A", exact=True)).get_by_role("button", name="Déplier la branche").click()

    expect(page.locator(".mindmap-node", has_text="A21")).to_be_visible()
    assert wiki.fichier(FILE) == before  # replier ne change pas la carte


def test_the_whole_mindmap_is_exported_as_a_png_image(wiki, tmp_path):
    import struct

    page, _ = open_map(wiki, "- Objectifs <!-- couleur: vert -->\n  - Clients\n    > Une note.\n  - Partenaires\n")
    page.get_by_role("button", name="Zoom avant").click()  # le zoom de l'écran ne change pas l'image

    with page.expect_download() as download:
        page.get_by_role("button", name="Exporter en image").click()
    path = tmp_path / "carte.png"
    download.value.save_as(path)
    data = path.read_bytes()

    assert download.value.suggested_filename == "Lancement.png"
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    assert width > 400 and height > 100
    # L'image n'est pas vide : beaucoup de pixels diffèrent du fond (coin en haut à gauche), dont du vert (la racine).
    import base64
    counts = page.evaluate("""async (src) => {
        const image = new Image();
        image.src = src;
        await image.decode();
        const canvas = Object.assign(document.createElement("canvas"), { width: image.width, height: image.height });
        const context = canvas.getContext("2d");
        context.drawImage(image, 0, 0);
        const pixels = context.getImageData(0, 0, image.width, image.height).data;
        const [r0, g0, b0] = pixels;
        let different = 0, green = 0;
        for (let i = 0; i < pixels.length; i += 4) {
            const [r, g, b] = [pixels[i], pixels[i + 1], pixels[i + 2]];
            if (Math.abs(r - r0) + Math.abs(g - g0) + Math.abs(b - b0) > 30) different++;
            if (g > 150 && r < 80 && b < 120) green++;
        }
        return { different, green };
    }""", "data:image/png;base64," + base64.b64encode(data).decode())
    assert counts["different"] > 2000
    assert counts["green"] > 50


def test_after_a_network_cut_it_says_so_and_the_next_change_is_saved_with_the_lost_one(wiki):
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    saved(wiki, "- Objectifs\n")
    cut = "**/api/workspaces/*/mindmap/**"
    page.route(cut, lambda route: route.abort())
    page.keyboard.press("Tab")
    page.locator(".mindmap-input").fill("Clients")
    page.keyboard.press("Enter")
    expect(page.locator(".toast.error").first).to_be_visible()

    page.unroute(cut)
    add_root(page, 150, 420, "Risques")

    saved(wiki, "- Objectifs\n  - Clients\n- Risques\n")


def test_a_late_reading_of_the_map_does_not_undo_a_change_made_meanwhile(wiki):
    """Après un titre modifié, la carte est relue (titres mis en forme). Si un changement est fait pendant ce temps,
    la relecture arrivée en retard ne le défait pas, et l'enregistrement suivant ne l'efface pas du fichier."""
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    saved(wiki, "- Objectifs\n")
    held, holding = [], [True]
    page.route("**/mindmap/**", lambda route: held.append(route) if holding[0] and route.request.method == "GET" else route.continue_())

    page.locator(".mindmap-node", has_text="Objectifs").dblclick()
    page.locator(".mindmap-input").fill("Buts")
    page.keyboard.press("Enter")  # enregistré, puis relu : la relecture est retenue
    for _ in range(50):
        if held:
            break
        page.wait_for_timeout(50)
    page.locator(".mindmap-node").first.click(button="right")  # son titre mis en forme attend la relecture
    page.get_by_role("menuitem", name="Vert").click()  # changé pendant la relecture
    holding[0] = False
    held.pop().continue_()  # la relecture arrive en retard
    page.wait_for_timeout(300)
    add_root(page, 150, 420, "Risques")  # l'enregistrement suivant

    saved(wiki, "- Buts <!-- couleur: vert -->\n- Risques\n")
    expect(page.locator(".mindmap-node", has_text="Buts")).to_have_class(re.compile("color-vert"))


def test_a_change_that_could_not_be_sent_is_kept_even_if_the_map_can_be_read_again(wiki):
    """Coupure pendant l'enregistrement seulement : la carte relue ne remplace pas ce qui n'a pas pu partir."""
    page = new_mindmap(wiki)
    add_root(page, 150, 120, "Objectifs")
    saved(wiki, "- Objectifs\n")
    cut = [True]
    page.route("**/mindmap/**", lambda route: route.abort() if cut[0] and route.request.method == "PUT" else route.continue_())
    page.keyboard.press("Tab")
    page.locator(".mindmap-input").fill("Clients")
    page.keyboard.press("Enter")
    expect(page.locator(".toast.error").first).to_be_visible()

    cut[0] = False
    expect(page.locator(".mindmap-node", has_text="Clients")).to_be_visible()  # toujours à l'écran
    add_root(page, 150, 420, "Risques")

    saved(wiki, "- Objectifs\n  - Clients\n- Risques\n")
