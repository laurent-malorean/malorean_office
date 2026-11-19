"""Le sens des dépendances entre couches (spec/code.md, § 1) : vérifié à chaque commit, pas seulement écrit."""

from pathlib import Path

from tests.architecture import JS_TOLERATED, import_violations, long_files, long_functions, long_js_functions, silenced_errors

SRC = Path(__file__).parents[1] / "src" / "wiki"
WEB = Path(__file__).parents[1] / "web"


def _tree(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, source in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    return tmp_path


def test_the_code_respects_the_layers():
    assert import_violations(SRC) == []


def test_allowed_imports_are_not_reported(tmp_path):
    root = _tree(tmp_path, {
        "domain/model.py": "from wiki.domain import crm\nimport re\n",
        "application/use.py": "from wiki.domain.model import Page\nfrom wiki.application import ports\n",
        "api/routes.py": "from wiki.application.use import Use\nfrom wiki.domain.model import Page\nimport fastapi\n",
        "infrastructure/files.py": "from wiki.application.ports import Store\nfrom wiki.domain.model import Page\n",
        "main.py": "from wiki.api.routes import routes\nfrom wiki.infrastructure.files import Files\n",
    })
    assert import_violations(root) == []


def test_the_domain_does_not_import_the_application(tmp_path):
    root = _tree(tmp_path, {"domain/model.py": "from wiki.application.ports import Store\n"})
    assert import_violations(root) == ["domain/model.py : domain n'importe pas wiki.application"]


def test_the_application_does_not_import_the_api_or_the_infrastructure(tmp_path):
    root = _tree(tmp_path, {
        "application/a.py": "from wiki.api.app import create_app\n",
        "application/b.py": "import wiki.infrastructure.files\n",
    })
    assert import_violations(root) == [
        "application/a.py : application n'importe pas wiki.api",
        "application/b.py : application n'importe pas wiki.infrastructure",
    ]


def test_the_api_does_not_import_the_infrastructure(tmp_path):
    root = _tree(tmp_path, {"api/routes.py": "from wiki.infrastructure.files import Files\n"})
    assert import_violations(root) == ["api/routes.py : api n'importe pas wiki.infrastructure"]


def test_the_infrastructure_does_not_import_the_api(tmp_path):
    root = _tree(tmp_path, {"infrastructure/files.py": "from wiki.api.app import create_app\n"})
    assert import_violations(root) == ["infrastructure/files.py : infrastructure n'importe pas wiki.api"]


def test_an_import_inside_a_function_is_reported(tmp_path):
    root = _tree(tmp_path, {"domain/model.py": "def f():\n    from wiki.infrastructure import files\n"})
    assert import_violations(root) == ["domain/model.py : domain n'importe pas wiki.infrastructure"]


def test_the_domain_and_the_application_use_only_the_standard_library(tmp_path):
    root = _tree(tmp_path, {
        "domain/model.py": "import fastapi\n",
        "application/use.py": "from pydantic import BaseModel\nimport asyncio\n",
    })
    assert import_violations(root) == [
        "application/use.py : application n'importe pas la bibliothèque externe pydantic",
        "domain/model.py : domain n'importe pas la bibliothèque externe fastapi",
    ]


def test_the_assembly_is_free_to_import_every_layer(tmp_path):
    root = _tree(tmp_path, {"main.py": "from wiki.domain import model\nfrom wiki.application import ports\n"})
    assert import_violations(root) == []


def test_no_broad_except_swallows_an_error_in_the_code():
    assert silenced_errors(SRC) == []


def test_a_broad_except_that_ignores_the_error_is_reported(tmp_path):
    root = _tree(tmp_path, {
        "a.py": "try:\n    f()\nexcept Exception:\n    pass\n",
        "b.py": "try:\n    f()\nexcept:\n    x = 1\n",
        "c.py": "try:\n    f()\nexcept (OSError, BaseException):\n    x = 1\n",
    })
    assert silenced_errors(root) == [
        "a.py:3 : except large qui avale l'erreur en silence",
        "b.py:3 : except large qui avale l'erreur en silence",
        "c.py:3 : except large qui avale l'erreur en silence",
    ]


def test_a_broad_except_that_cleans_up_and_raises_again_is_fine(tmp_path):
    root = _tree(tmp_path, {"a.py": "try:\n    f()\nexcept BaseException:\n    undo()\n    raise\n"})
    assert silenced_errors(root) == []


def test_a_broad_except_that_logs_the_error_is_fine(tmp_path):
    root = _tree(tmp_path, {"a.py": "try:\n    f()\nexcept Exception:\n    log.exception('en échec')\n"})
    assert silenced_errors(root) == []


def test_a_broad_except_marked_with_its_reason_is_fine(tmp_path):
    root = _tree(tmp_path, {"a.py": "try:\n    f()\nexcept Exception as e:  # noqa: BLE001 — écrit dans la page\n    text = str(e)\n"})
    assert silenced_errors(root) == []


def test_a_narrow_except_is_not_concerned(tmp_path):
    root = _tree(tmp_path, {"a.py": "try:\n    f()\nexcept FileNotFoundError:\n    pass\n"})
    assert silenced_errors(root) == []


def test_no_function_is_longer_than_sixty_lines():
    assert long_functions(SRC, 60) == []


def test_a_function_longer_than_the_limit_is_reported_with_its_length(tmp_path):
    body = "".join(f"    x{i} = {i}\n" for i in range(5))
    root = _tree(tmp_path, {"a.py": f"def short():\n    return 1\n\n\ndef long():\n{body}", "b.py": "class C:\n    def method(self):\n" + body.replace("    x", "        x")})

    assert long_functions(root, 5) == ["a.py:5 : long fait 6 lignes (5 au plus)", "b.py:2 : method fait 6 lignes (5 au plus)"]


def test_no_source_file_is_longer_than_six_hundred_lines():
    assert long_files([SRC, WEB], 600) == []


def test_a_file_longer_than_the_limit_is_reported_with_its_length(tmp_path):
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "big.js").write_text("x\n" * 7, encoding="utf-8")
    (tmp_path / "web" / "small.js").write_text("x\n" * 3, encoding="utf-8")
    (tmp_path / "web" / "notes.md").write_text("x\n" * 9, encoding="utf-8")

    assert long_files([tmp_path / "web"], 5) == ["web/big.js : 7 lignes (5 au plus)"]


def test_a_javascript_function_longer_than_the_limit_is_reported_unless_tolerated_at_that_length(tmp_path):
    body = "".join(f"  x{i} = {i};\n" for i in range(5))
    (tmp_path / "a.js").write_text(
        f"export function long() {{\n{body}}}\n\nconst arrow = (a) => {{\n{body}}};\n\nfunction short() {{\n  return 1;\n}}\n", encoding="utf-8")

    assert long_js_functions(tmp_path, 5, {}) == ["a.js:1 : long fait 7 lignes (5 au plus)", "a.js:9 : arrow fait 7 lignes (5 au plus)"]
    assert long_js_functions(tmp_path, 5, {"a.js:long": 7, "a.js:arrow": 7}) == []
    assert long_js_functions(tmp_path, 5, {"a.js:long": 6, "a.js:arrow": 7}) == ["a.js:1 : long fait 7 lignes (6 au plus)"]


def test_no_javascript_function_is_longer_than_sixty_lines_beyond_the_ones_already_known():
    assert long_js_functions(WEB, 60, JS_TOLERATED) == []
