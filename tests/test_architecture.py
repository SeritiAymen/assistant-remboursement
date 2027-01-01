"""Règles de dépendance entre modules."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1] / "src" / "remboursement"

# module : ce qu'il a le droit d'importer
ALLOWED = {
    "inference": set(),
    "extraction": {"inference"},
    "checks": {"rules"},
    "rules": set(),
    "workflow": {"extraction", "checks", "rules"},
    "api": {"workflow"},
}


def imported_modules(source):
    """Modules de `remboursement` importés par un code source."""
    names = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names += [f"{node.module}.{alias.name}" for alias in node.names]
    return {n.split(".")[1] for n in names if n.startswith("remboursement.")}


@pytest.mark.parametrize("module", ALLOWED)
def test_module_respects_dependencies(module):
    for path in (ROOT / module).rglob("*.py"):
        imported = imported_modules(path.read_text(encoding="utf-8"))
        forbidden = imported - ALLOWED[module] - {module}
        assert not forbidden, f"{path.name} importe {forbidden}"
