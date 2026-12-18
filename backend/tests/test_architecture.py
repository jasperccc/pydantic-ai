"""用 import 方向断言分层没被绕开：api → services → repositories → models。"""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def _imports_of(package: str) -> set[str]:
    target = APP / package
    files = target.rglob("*.py") if target.is_dir() else [APP / f"{package}.py"]
    return {module for path in files for module in _imported_modules(path)}


def _assert_no_import(imports: set[str], forbidden: str) -> None:
    hits = [
        module
        for module in imports
        if module == forbidden or module.startswith(forbidden + ".")
    ]
    assert not hits, f"不允许 import {forbidden}，实际：{sorted(hits)}"


def test_services_do_not_depend_on_api_or_fastapi():
    imports = _imports_of("services")
    _assert_no_import(imports, "fastapi")
    _assert_no_import(imports, "app.api")
    _assert_no_import(imports, "app.dependencies")


def test_repositories_do_not_depend_on_services_or_api():
    imports = _imports_of("repositories")
    for forbidden in ("app.services", "app.api", "app.dependencies", "fastapi"):
        _assert_no_import(imports, forbidden)


def test_utils_do_not_depend_on_business_layers():
    imports = _imports_of("utils")
    for forbidden in (
        "app.services",
        "app.repositories",
        "app.models",
        "app.api",
        "app.dependencies",
        "fastapi",
    ):
        _assert_no_import(imports, forbidden)


def test_api_does_not_touch_repositories_directly():
    _assert_no_import(_imports_of("api"), "app.repositories")
