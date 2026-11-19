"""Le contrôleur du sens des dépendances entre couches (spec/code.md, § 1) : lit les imports de chaque fichier de
src/wiki/ (y compris ceux écrits dans une fonction) et rend ce qui sort des règles."""

import ast
import sys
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
