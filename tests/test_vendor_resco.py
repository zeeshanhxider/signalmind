"""Whitebox tests: the vendored RESCO files are exactly the upstream files.

``vendor/resco/MANIFEST.sha256`` lists the SHA-256 of every file copied from RESCO
commit f1ed9a1 (code, configs, network, and the five demand files extracted from
``grid4x4.zip``). These tests are what lets us say "unmodified" in the viva.

Partitions:
- manifest entry whose file matches (pass) / is missing / has a different hash;
- file present under vendor/resco but not in the manifest (an unrecorded addition);
- the manifest covers the files CLAUDE.md names (FRAP model, DQN, state, reward, wrappers,
  network, five demand files, licences).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

VENDOR = Path(__file__).resolve().parent.parent / "vendor" / "resco"
MANIFEST = VENDOR / "MANIFEST.sha256"
# Files of ours that live next to the vendored ones.
OURS = {"README.md", "MANIFEST.sha256"}


def _manifest() -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in MANIFEST.read_text().splitlines():
        digest, rel = line.split(maxsplit=1)
        entries[rel] = digest
    return entries


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("rel", sorted(_manifest()))
def test_vendored_file_matches_upstream_hash(rel: str) -> None:
    path = VENDOR / rel
    assert path.is_file(), f"missing vendored file: {rel}"
    assert _sha256(path) == _manifest()[rel], f"vendored file was modified: {rel}"


def test_no_unrecorded_files_in_vendor() -> None:
    listed = set(_manifest())
    present = {
        p.relative_to(VENDOR).as_posix()
        for p in VENDOR.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    extra = present - listed - OURS
    assert not extra, f"files under vendor/resco that are not in the manifest: {sorted(extra)}"


def test_manifest_covers_required_files() -> None:
    required = {
        "LICENSE",
        "resco_benchmark/agents/action_value/mplight.py",
        "resco_benchmark/agents/action_value/pfrl_dqn.py",
        "resco_benchmark/mdp_options/states.py",
        "resco_benchmark/mdp_options/rewards.py",
        "resco_benchmark/traffic_signal.py",
        "resco_benchmark/multi_signal.py",
        "resco_benchmark/main.py",
        "resco_benchmark/environments/grid4x4/LICENSE",
        "resco_benchmark/environments/grid4x4/grid4x4.net.xml",
    } | {f"resco_benchmark/environments/grid4x4/grid4x4_{i}.rou.xml" for i in range(1, 6)}
    assert required <= set(_manifest())
