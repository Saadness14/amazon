"""Shared fixtures.

Both skills ship a module named `calculator.py`, so they are loaded under
distinct module names via importlib rather than plain imports.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FBA_SCRIPTS = REPO_ROOT / "amazon-fba-calculator" / "scripts"
TARIFF_SCRIPTS = REPO_ROOT / "tariff-calculator-amazon" / "scripts"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    # The tariff calculator imports hs_lookup as a sibling module.
    original_path = list(sys.path)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = original_path
    return module


@pytest.fixture(scope="session")
def fba() -> ModuleType:
    return _load("fba_calculator", FBA_SCRIPTS / "calculator.py")


@pytest.fixture(scope="session")
def tariff() -> ModuleType:
    return _load("tariff_calculator", TARIFF_SCRIPTS / "calculator.py")


@pytest.fixture(scope="session")
def hs() -> ModuleType:
    return _load("hs_lookup_mod", TARIFF_SCRIPTS / "hs_lookup.py")
