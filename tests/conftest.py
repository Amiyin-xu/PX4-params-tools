from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest


@pytest.fixture
def tmp_path() -> Path:
    """Use a fresh workspace-local temp directory for tests.

    Windows may leave pytest temp directories in a state where even stat/delete
    is denied. Use a UUID path and never probe or clean old temp directories in
    fixture setup, so stale locked paths cannot break new test runs.
    """
    root = Path(__file__).resolve().parents[2] / ".pytest_tmp_runs"
    root.mkdir(exist_ok=True)
    path = root / uuid4().hex
    path.mkdir()
    return path
