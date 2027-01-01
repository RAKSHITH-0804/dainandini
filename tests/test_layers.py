"""The layers only depend on the ones below them (see Architecture in README.md)."""
import ast

import pytest

from conftest import ROOT

PACKAGE = ROOT / "dainandini"
ALLOWED = {
    "core": {"core"},
    "services": {"core", "services"},
    "demo": {"core", "demo"},
    "ui": {"core", "services", "demo", "ui"},
}


@pytest.mark.parametrize("layer", ALLOWED)
def test_layer_imports_only_lower_layers(layer):
    files = list((PACKAGE / layer).rglob("*.py"))
    assert len(files) > 1
    for file in files:
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else \
                    [a.name for a in node.names] if isinstance(node, ast.Import) else []
            for name in names:
                if name.startswith("dainandini"):
                    assert name.split(".")[1] in ALLOWED[layer], f"{file.name} imports {name}"
