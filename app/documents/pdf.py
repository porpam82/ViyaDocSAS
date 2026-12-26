"""Deterministic PDF export for published SAS 9.4 Word reports."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path


def convert_docx_to_pdf(source: Path, target: Path) -> dict:
    """Export a DOCX with the existing isolated LibreOffice/UNO exporter."""
    source = Path(source).resolve(strict=True)
    target = Path(target).resolve()
    if source == target or target.exists():
        raise ValueError("PDF target must be new and distinct from the DOCX")
    script = Path(__file__).resolve().parents[2] / "scripts" / "render_sas94_pagination.py"
    if not script.is_file():
        raise FileNotFoundError("The PDF export tool is not installed")
    python = os.environ.get("VIYADOCSAS_PAGINATION_PYTHON", "/usr/bin/python3")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sas94-pdf-") as directory:
        report = Path(directory) / "export.json"
        completed = subprocess.run(
            [python, str(script), str(source), str(target), str(report)],
            check=False, capture_output=True, text=True, timeout=180,
        )
        if completed.returncode != 0 or not target.is_file():
            raise RuntimeError("LibreOffice could not export the SAS 9.4 PDF")
        try:
            details = json.loads(report.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RuntimeError("The SAS 9.4 PDF export was not validated") from exc
    if details.get("status") != "passed" or details.get("source_unchanged") is not True:
        raise RuntimeError("The SAS 9.4 PDF export did not pass validation")
    from pypdf import PdfReader
    try:
        pages = len(PdfReader(str(target)).pages)
    except Exception as exc:
        raise RuntimeError("The generated SAS 9.4 PDF is structurally invalid") from exc
    if pages < 1:
        raise RuntimeError("The generated SAS 9.4 PDF has no pages")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if details.get("pdf_sha256") != digest:
        raise RuntimeError("The generated SAS 9.4 PDF hash was not confirmed")
    return {"status": "passed", "source_sha256": details.get("source_sha256"),
            "pdf_sha256": digest, "pages": pages,
            "tool": "scripts/render_sas94_pagination.py",
            "policy": details.get("policy", "")}


def validate_pdf(path: Path) -> dict:
    """Validate a published PDF without changing it."""
    from pypdf import PdfReader
    path = Path(path).resolve(strict=True)
    try:
        pages = len(PdfReader(str(path)).pages)
    except Exception as exc:
        raise ValueError("The published PDF is structurally invalid") from exc
    if pages < 1:
        raise ValueError("The published PDF has no pages")
    return {"status": "passed", "pages": pages,
            "pdf_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
