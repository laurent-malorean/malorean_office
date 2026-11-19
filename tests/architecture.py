"""Les contrôleurs d'architecture (spec/code.md) : le sens des dépendances entre couches (§ 1), lu dans les imports de
chaque fichier de src/wiki/ (y compris ceux écrits dans une fonction), et les erreurs avalées en silence (§ 5)."""

import ast
import re
import sys
from collections.abc import Mapping
from pathlib import Path

# Pour chaque couche, les couches du wiki qu'elle n'a pas le droit d'importer.
FORBIDDEN = {
    "domain": {"application", "api", "infrastructure"},
    "application": {"api", "infrastructure"},
    "api": {"infrastructure"},
    "infrastructure": {"api"},
}
# Les couches qui n'utilisent que la bibliothèque standard et le wiki.
STANDARD_ONLY = {"domain", "application"}


def import_violations(source_root: Path) -> list[str]:
    """Les imports interdits sous source_root (le dossier wiki/), « fichier : raison », triés par fichier."""
    found = []
    for path in sorted(source_root.rglob("*.py")):
        relative = path.relative_to(source_root)
        layer = relative.parts[0] if len(relative.parts) > 1 else ""
        if layer not in FORBIDDEN:
            continue
        for module in _imported_modules(path):
            top, *rest = module.split(".")
            if top == "wiki":
                target = rest[0] if rest else ""
                if target in FORBIDDEN[layer]:
                    found.append(f"{relative.as_posix()} : {layer} n'importe pas wiki.{target}")
            elif layer in STANDARD_ONLY and top not in sys.stdlib_module_names:
                found.append(f"{relative.as_posix()} : {layer} n'importe pas la bibliothèque externe {top}")
    return found


def _imported_modules(path: Path) -> list[str]:
    modules = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.append(node.module)
    return modules


BROAD = {"Exception", "BaseException"}
LOGGING = {"exception", "error", "warning", "critical"}


def silenced_errors(source_root: Path) -> list[str]:
    """Les « except » larges (Exception, BaseException, ou sans type) qui avalent l'erreur : « fichier:ligne : … ».
    Un except large est permis s'il relève l'erreur (raise), la journalise, ou porte sa raison (noqa: BLE001)."""
    found = []
    for path in sorted(source_root.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        lines = source.splitlines()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ExceptHandler) and _is_broad(node) and not _handles(node, lines[node.lineno - 1]):
                found.append(f"{path.relative_to(source_root).as_posix()}:{node.lineno} : except large qui avale l'erreur en silence")
    return found


def _is_broad(handler: ast.ExceptHandler) -> bool:
    if handler.type is None:
        return True
    caught = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any(isinstance(t, ast.Name) and t.id in BROAD for t in caught)


def _handles(handler: ast.ExceptHandler, line: str) -> bool:
    if "noqa: BLE001" in line:
        return True
    nodes = [n for statement in handler.body for n in ast.walk(statement)]
    return any(isinstance(n, ast.Raise) for n in nodes) or any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in LOGGING for n in nodes
    )


def long_functions(source_root: Path, max_lines: int) -> list[str]:
    """Les fonctions de plus de max_lines lignes : « fichier:ligne : nom fait N lignes (max_lines au plus) »."""
    found = []
    for path in sorted(source_root.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = node.end_lineno - node.lineno + 1
                if length > max_lines:
                    found.append(f"{path.relative_to(source_root).as_posix()}:{node.lineno} : {node.name} fait {length} lignes ({max_lines} au plus)")
    return found


def long_files(roots: list[Path], max_lines: int) -> list[str]:
    """Les fichiers source (.py, .js) de plus de max_lines lignes : « dossier/fichier : N lignes (max_lines au plus) »."""
    found = []
    for root in roots:
        for path in sorted([*root.rglob("*.py"), *root.rglob("*.js")]):
            length = len(path.read_text(encoding="utf-8").splitlines())
            if length > max_lines:
                found.append(f"{root.name}/{path.relative_to(root).as_posix()} : {length} lignes ({max_lines} au plus)")
    return found


# Les fonctions JavaScript de plus de 60 lignes qui existaient avant ce contrôle : « fichier:nom » → leur longueur. On ne
# les aggrave pas (elles ne grandissent pas) et on les réduit en y touchant ; suivies dans TODO.md (« Qualité du code »).
JS_TOLERATED = {
    "block-editor.js:attachBlockEditor": 406, "mindmap.js:attachMindMap": 387, "block-editor.js:edit": 303,
    "kanban.js:attachKanban": 142, "page-tools.js:createPageTools": 133, "block-create.js:blockCreation": 125,
    "block-handle.js:attachBlockHandle": 116, "offline-ui.js:createOfflineUi": 115, "sidebar-tree.js:createSidebarTree": 113,
    "sidebar.js:createSidebar": 111, "properties.js:renderProperties": 97, "trash-view.js:renderTrash": 94,
    "dictation-button.js:dictatable": 87, "crm-sheets.js:attachCrmPerson": 85, "source-editor.js:openSourceEditor": 81,
    "synced-document.js:syncedDocument": 77, "app.js:renderPage": 76, "dictation-engines.js:webSpeechEngine": 71,
}

_JS_FUNCTION = re.compile(
    r"^(?P<indent>\s*)(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*(?P<name>\w+)\s*\("
    r"|^(?P<indent2>\s*)(?:export\s+)?const\s+(?P<name2>\w+)\s*=\s*(?:async\s+)?(?:\([^)]*\)|\w+)\s*=>\s*\{\s*$")


def long_js_functions(web_root: Path, max_lines: int, tolerated: Mapping[str, int]) -> list[str]:
    """Les fonctions JavaScript (function, ou const f = (…) => {) de plus de max_lines lignes, sauf celles tolérées à leur
    longueur : « fichier:ligne : nom fait N lignes (limite au plus) ». Le bloc finit à l'accolade fermante de même retrait
    (le code est mis en forme de façon régulière : une ligne contenant seulement « } » au retrait de la fonction)."""
    found = []
    for path in sorted(web_root.glob("*.js")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for start, line in enumerate(lines):
            match = _JS_FUNCTION.match(line)
            if not match:
                continue
            indent = match.group("indent") if match.group("indent") is not None else match.group("indent2")
            name = match.group("name") or match.group("name2")
            end = next((i for i in range(start + 1, len(lines)) if re.fullmatch(rf"{indent}\}}[;),]*", lines[i])), None)
            length = end - start + 1 if end is not None else 0
            limit = tolerated.get(f"{path.name}:{name}", max_lines)
            if length > limit:
                found.append(f"{path.name}:{start + 1} : {name} fait {length} lignes ({limit} au plus)")
    return found
