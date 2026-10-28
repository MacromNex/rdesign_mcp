"""Shared fixtures for the RDesign MCP regression suite."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
# The model scripts are only safe to import in the pin3.9 environment.
# MCP-level tests import src and the dependency-light core explicitly.
for path in (SRC, SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


@pytest.fixture
def project_root() -> Path:
    return ROOT


@pytest.fixture
def tmp_workspace(tmp_path: Path) -> Path:
    return tmp_path


@pytest.fixture
def sample_pdb(project_root: Path) -> Path:
    return project_root / "examples" / "data" / "sample.pdb"


@pytest.fixture
def model_env() -> Path:
    path = os.environ.get("RDESIGN_MODEL_PYTHON")
    if not path or not Path(path).is_file():
        pytest.skip("RDESIGN_MODEL_PYTHON is required for model integration tests")
    return Path(path)
