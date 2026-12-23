"""Versioned SAS 9.4 baseline resolution and integrity checks.

The baseline is an application resource.  This module deliberately accepts a
single directory and a sha256 manifest.  It never falls back to private
validation paths or to the historical simple baseline.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path


BASELINE_RELATIVE = Path("resources/baseline/UNIVERSAL_BASELINE_CLOSED")
MANIFEST_NAME = "UNIVERSAL_BASELINE_CLOSED.sha256"


def resolve_root() -> Path:
    configured = os.environ.get("SAS94_BASELINE_ROOT")
    if configured:
        root = Path(configured).expanduser().resolve()
    else:
        # app/platforms/sas94 -> repository root
        root = (Path(__file__).resolve().parents[3] / BASELINE_RELATIVE).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"SAS 9.4 baseline directory does not exist: {root}")
    return root


def _manifest_path(root: Path) -> Path:
    candidates = (root / MANIFEST_NAME, root.parent / MANIFEST_NAME)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"SAS 9.4 baseline manifest does not exist beside {root}")


def validate(root: Path | None = None) -> dict:
    root = (root or resolve_root()).resolve()
    manifest = _manifest_path(root)
    checked = 0
    expected = {}
    for line_number, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        parts = line.split(maxsplit=1)
        if len(parts) != 2 or len(parts[0]) != 64:
            raise ValueError(f"Invalid baseline manifest line {line_number}")
        relative = Path(parts[1].removeprefix("./"))
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"Invalid baseline manifest path at line {line_number}")
        if relative.name == ".LOCKED":
            raise ValueError("The baseline manifest must not replace .LOCKED")
        if relative in expected and expected[relative] != parts[0]:
            raise ValueError(f"Duplicate baseline manifest entry: {relative}")
        expected[relative] = parts[0]
    for relative, wanted in expected.items():
        path = root / relative
        if not path.is_file():
            raise FileNotFoundError(f"Baseline manifest file is missing: {relative}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != wanted:
            raise ValueError(f"Baseline manifest hash mismatch: {relative}")
        checked += 1
    return {
        "root": str(root),
        "manifest": str(manifest),
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "files_checked": checked,
        "baseline_sha256": hashlib.sha256(
            ("\n".join(f"{digest}  {relative.as_posix()}" for relative, digest in sorted(expected.items())) + "\n").encode()
        ).hexdigest(),
        "locked": (root / ".LOCKED").is_file(),
    }


def metadata() -> dict:
    """Return validated metadata for report provenance."""
    return validate()
