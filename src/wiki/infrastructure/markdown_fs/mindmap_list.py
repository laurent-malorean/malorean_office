"""La liste à puces d'une carte mentale, lue et réécrite sans rien perdre : le fichier d'une carte est iso avec celui de
Malorean Notes. Les lignes que l'application ne comprend pas (lignes hors format) restent à leur place, et seul ce que
le geste change est réécrit : un nœud inchangé garde sa ligne octet pour octet.

Chaque puce ouvre un segment : elle-même, puis les lignes jusqu'à la puce suivante (ses détails, ses lignes hors format).
Écrire, c'est comparer les nœuds d'avant et d'après, garder le segment des nœuds inchangés, réécrire la puce et le détail
de ceux qui changent, écrire les nouveaux, et laisser en place les lignes hors format de ceux qui disparaissent."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher

from wiki.domain.mindmap import Node, Root, mindmap_color

_ITEM = re.compile(r"^([ \t]*)([-*+][ \t]+)(.*\S)[ \t]*$")
_QUOTE = re.compile(r"^([ \t]*)>[ ]?(.*)$")
_COLOR = re.compile(r"\s*<!--\s*couleur\s*:\s*([^\s>]*)\s*-->\s*$", re.IGNORECASE)
_STEP = 2  # espaces par niveau, quand le fichier n'en dit rien
_TAB = 4

Key = tuple[int, str, str, str]  # (profondeur, titre, couleur, détail) : ce qui fait qu'un nœud a changé ou non


@dataclass(frozen=True)
class Entry:
    """Une puce du fichier d'avant : où elle est, ce qu'elle dit, et les lignes de détail qui sont les siennes."""

    key: Key
    indent: int  # retrait de la puce, tabulations comptées pour 4 espaces
    prefix: str  # retrait et marqueur tels qu'écrits : « ␣␣- »
    title: str  # le titre tel qu'écrit, sans son commentaire de couleur
    comment: str  # le commentaire de couleur tel qu'écrit, avec l'espace qui le précède ; vide sans couleur
    first: int  # numéro de la ligne de la puce
    end: int  # numéro de la première ligne après son segment
    quotes: tuple[int, ...]  # numéros de ses lignes de détail (possiblement dans le segment d'un descendant)

    @property
    def depth(self) -> int:
        return self.key[0]


@dataclass(frozen=True)
class ParsedList:
    body: str
    lines: tuple[str, ...]
    entries: tuple[Entry, ...]
    nodes: tuple[Node, ...]  # les nœuds racines


def parse_list(body: str) -> ParsedList:
    lines = _lines(body)
    bullets: list[tuple[int, re.Match[str]]] = []
    quotes: list[list[tuple[int, str]]] = []  # par puce : (numéro de ligne, texte) de ses détails
    for number, line in enumerate(lines):
        if (match := _ITEM.match(line)) and _split_color(match[3])[0].strip():  # une puce sans texte n'est pas un nœud
            bullets.append((number, match))
            quotes.append([])
        elif (match := _QUOTE.match(line)) and bullets:
            owner = _owner(bullets, _width(match[1]))
            if owner is not None:
                quotes[owner].append((number, match[2]))
    entries: list[Entry | None] = []
    nodes = _Reader(lines, bullets, quotes, entries).read(-1, 0)
    return ParsedList(body, tuple(lines), tuple(e for e in entries if e), tuple(nodes))


def _lines(body: str) -> list[str]:
    lines = body.split("\n")
    if lines[-1] == "":  # le retour à la ligne final n'ouvre pas une ligne de plus
        lines.pop()
    return lines


def _width(indent: str) -> int:
    return len(indent.expandtabs(_TAB))


def _owner(bullets: list[tuple[int, re.Match[str]]], indent: int) -> int | None:
    """La puce à laquelle appartient une ligne de détail : la dernière au-dessus dont le retrait est plus petit."""
    return next((i for i in range(len(bullets) - 1, -1, -1) if _width(bullets[i][1][1]) < indent), None)


class _Reader:
    """Les nœuds de la liste : un nœud a pour enfants les puces suivantes dont le retrait est plus grand que le sien."""

    def __init__(self, lines: list[str], bullets: list, quotes: list, entries: list[Entry | None]) -> None:
        self._lines, self._bullets, self._quotes, self._entries = lines, bullets, quotes, entries
        self._position = 0

    def read(self, indent: int, depth: int) -> list[Node]:
        nodes: list[Node] = []
        while self._position < len(self._bullets) and _width(self._bullets[self._position][1][1]) > indent:
            nodes.append(self._node(depth))
        return nodes

    def _node(self, depth: int) -> Node:
        index, self._position = self._position, self._position + 1
        slot = len(self._entries)
        self._entries.append(None)  # la place du nœud, avant ses enfants : les entrées sont dans l'ordre du fichier
        number, match = self._bullets[index]
        own = _width(match[1])
        title, comment, color = _split_color(match[3])
        children = self.read(own, depth + 1)
        note = "\n".join(text for _, text in self._quotes[index])
        node = Node(title, tuple(children), note, color)
        end = self._bullets[index + 1][0] if index + 1 < len(self._bullets) else len(self._lines)
        quotes = tuple(n for n, _ in self._quotes[index])
        self._entries[slot] = Entry(_key(depth, node), own, match[1] + match[2], title, comment, number, end, quotes)
        return node


def _split_color(text: str) -> tuple[str, str, str]:
    """(titre, commentaire tel qu'écrit, couleur de la palette) d'une puce ; une couleur inconnue donne ""."""
    found = _COLOR.search(text)
    if not found:
        return text, "", ""
    return text[: found.start()], text[found.start():], mindmap_color(found[1])


# --- Écrire ---


def merge_list(parsed: ParsedList, roots: Iterable[Root]) -> str:
    """La liste du fichier avec ces nœuds : ce qui n'a pas changé reste tel quel. Rend le corps du fichier."""
    new = _flatten(roots)
    old_keys = [entry.key for entry in parsed.entries]
    new_keys = [_key(depth, node) for depth, node in new]
    if old_keys == new_keys:
        return parsed.body
    return _Merge(parsed, new).run(SequenceMatcher(None, old_keys, new_keys, autojunk=False).get_opcodes())


def _flatten(roots: Iterable[Root]) -> list[tuple[int, Node]]:
    flat: list[tuple[int, Node]] = []

    def walk(node: Node, depth: int) -> None:
        flat.append((depth, node))
        for child in node.children:
            walk(child, depth + 1)

    for root in roots:
        walk(root.node, 0)
    return flat


def _key(depth: int, node: Node) -> Key:
    return (depth, node.text, node.color, node.note)


class _Merge:
    def __init__(self, parsed: ParsedList, new: list[tuple[int, Node]]) -> None:
        self._parsed, self._new = parsed, new
        self._dropped: set[int] = set()  # lignes de détail de nœuds changés ou disparus
        self._parts: list[tuple[int | None, list[str]]] = []  # (entrée, sa puce), ou (rien, des lignes neuves)
        self._indents: dict[int, int] = {}
        for entry in parsed.entries:
            self._indents.setdefault(entry.depth, entry.indent)
        self._first_bullet = parsed.entries[0].first if parsed.entries else len(parsed.lines)

    def run(self, opcodes: list[tuple[str, int, int, int, int]]) -> str:
        for tag, i1, i2, j1, j2 in opcodes:
            if tag == "equal":
                self._parts += [(i, [self._parsed.lines[self._parsed.entries[i].first]]) for i in range(i1, i2)]
            elif tag == "replace" and i2 - i1 == j2 - j1:
                for i, j in zip(range(i1, i2), range(j1, j2), strict=True):
                    self._replace_one(i, j)
            else:
                self._parts.append((None, self._created(range(j1, j2))))
                self._parts += [(i, []) for i in range(i1, i2)]
                self._dropped.update(n for i in range(i1, i2) for n in self._parsed.entries[i].quotes)
        return self._text()

    def _replace_one(self, i: int, j: int) -> None:
        """Le nœud i d'avant devient le nœud j d'après : sa puce est réécrite sur place, son détail seulement s'il change."""
        entry, (depth, node) = self._parsed.entries[i], self._new[j]
        if entry.depth != depth:
            self._parts += [(None, self._created([j])), (i, [])]
            self._dropped.update(entry.quotes)
            return
        bullet = [self._bullet_line(entry, node)]
        if entry.key[3] != node.note:
            self._dropped.update(entry.quotes)
            bullet += self._note_lines(node, depth, entry.indent)
        self._parts.append((i, bullet))

    def _bullet_line(self, entry: Entry, node: Node) -> str:
        title = entry.title if entry.key[1] == node.text else node.text
        comment = entry.comment if entry.key[2] == node.color else _comment(node.color)
        return f"{entry.prefix}{title}{comment}"

    def _created(self, indexes: Iterable[int]) -> list[str]:
        lines: list[str] = []
        for j in indexes:
            depth, node = self._new[j]
            indent = self._indent(depth)
            lines.append(f"{' ' * indent}- {node.text}{_comment(node.color)}")
            lines += self._note_lines(node, depth, indent)
        return lines

    def _note_lines(self, node: Node, depth: int, own: int) -> list[str]:
        if not node.note:
            return []
        indent = " " * max(self._indent(depth + 1), own + 1)
        return [f"{indent}> {line}" if line else f"{indent}>" for line in node.note.split("\n")]

    def _indent(self, depth: int) -> int:
        """Le retrait d'une puce de cette profondeur : celui que le fichier lui donne déjà, sinon un cran de plus que
        la profondeur du dessus."""
        if depth == 0:
            return self._indents.get(0, 0)
        above = self._indent(depth - 1)
        return max(self._indents.get(depth, above + _STEP), above + 1)

    def _text(self) -> str:
        lines = list(self._parsed.lines[: self._first_bullet])
        for index, written in self._parts:
            lines += written if index is None else self._segment(index, written)
        return "\n".join(lines) + "\n" if lines else ""

    def _segment(self, index: int, bullet: list[str]) -> list[str]:
        entry = self._parsed.entries[index]
        lines: list[str] = []
        for number in range(entry.first, entry.end):
            if number == entry.first:
                lines += bullet
            elif number not in self._dropped:
                lines.append(self._parsed.lines[number])
        return lines


def _comment(color: str) -> str:
    return f" <!-- couleur: {color} -->" if color else ""
