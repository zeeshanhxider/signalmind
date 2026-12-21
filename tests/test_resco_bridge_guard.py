"""Whitebox tests for the pre-import guard in signalmind.resco_bridge.

RESCO's ``config/config.py`` runs ``shutil.rmtree`` at import time on every entry of its
parent folder whose name ends in ``build``, ``dist`` or ``.egg-info``. When the package is
installed non-editably, that parent folder is site-packages. The bridge therefore refuses
to import RESCO unless it is the vendored copy (next to ``MANIFEST.sha256``) and nothing in
that folder would be deleted.

Partitions for ``check_vendor_dir``:
- valid vendored folder (MANIFEST present, nothing doomed) → accepted;
- MANIFEST missing (e.g. site-packages after ``pip install .``) → RuntimeError;
- a doomed entry: directory ending in ``.egg-info`` / ``build`` / ``dist``, or a *file* with
  such a name → RuntimeError naming it;
- a name that only contains (not ends with) ``build`` → accepted.
End to end: a planted ``*.egg-info`` folder in the real vendor/resco makes ``load_resco``
raise before RESCO is imported, and the folder survives.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from signalmind import resco_bridge

REPO = Path(__file__).resolve().parent.parent
VENDOR = REPO / "vendor" / "resco"


def _vendor_like(tmp_path: Path) -> Path:
    (tmp_path / "resco_benchmark").mkdir()
    (tmp_path / "MANIFEST.sha256").write_text("")
    return tmp_path


def test_valid_vendor_dir_is_accepted(tmp_path: Path) -> None:
    resco_bridge.check_vendor_dir(_vendor_like(tmp_path))


def test_real_vendor_dir_is_accepted() -> None:
    assert resco_bridge.vendored_resco_dir() == VENDOR.resolve()


def test_missing_manifest_is_rejected(tmp_path: Path) -> None:
    (tmp_path / "resco_benchmark").mkdir()
    with pytest.raises(RuntimeError, match="vendored"):
        resco_bridge.check_vendor_dir(tmp_path)


@pytest.mark.parametrize("name", ["foo.egg-info", "xbuild", "dist"])
def test_doomed_directory_is_rejected(tmp_path: Path, name: str) -> None:
    vendor = _vendor_like(tmp_path)
    (vendor / name).mkdir()
    with pytest.raises(RuntimeError, match=name.replace(".", r"\.")):
        resco_bridge.check_vendor_dir(vendor)


def test_doomed_file_is_rejected(tmp_path: Path) -> None:
    vendor = _vendor_like(tmp_path)
    (vendor / "notes_build").write_text("x")
    with pytest.raises(RuntimeError, match="notes_build"):
        resco_bridge.check_vendor_dir(vendor)


def test_name_merely_containing_build_is_accepted(tmp_path: Path) -> None:
    vendor = _vendor_like(tmp_path)
    (vendor / "build_notes.txt").write_text("x")
    resco_bridge.check_vendor_dir(vendor)


def test_planted_egg_info_blocks_import_and_survives() -> None:
    # Runs in a fresh interpreter: other tests may already have imported RESCO here.
    script = (
        "import sys\n"
        "from signalmind import resco_bridge\n"
        "try:\n"
        "    resco_bridge.load_resco()\n"
        "except RuntimeError as e:\n"
        "    assert 'zz-guard-test' in str(e), e\n"
        "    assert 'resco_benchmark.config.config' not in sys.modules\n"
        "    print('BLOCKED')\n"
    )
    planted = VENDOR / "zz-guard-test.egg-info"
    planted.mkdir()
    try:
        proc = subprocess.run(
            [sys.executable, "-c", script], cwd=REPO, capture_output=True, text=True, timeout=120
        )
        assert "BLOCKED" in proc.stdout, proc.stdout + proc.stderr
        assert planted.is_dir()
    finally:
        shutil.rmtree(planted, ignore_errors=True)
