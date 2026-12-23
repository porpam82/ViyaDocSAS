from pathlib import Path
import hashlib

import pytest

from app.platforms.sas94.baseline import resolve_root, validate


def test_versioned_baseline_is_validated_and_locked():
    root = resolve_root()
    report = validate(root)
    assert root.name == 'UNIVERSAL_BASELINE_CLOSED'
    assert report['files_checked'] == 636
    assert report['locked'] is True
    assert report['manifest_sha256'] == '15a1d9bf1386f8941fca9fc98a4dca1d9216a930279a8af71c7f1394203558dc'


def test_baseline_validation_rejects_changed_content(tmp_path):
    root = tmp_path / 'baseline'
    root.mkdir()
    content = root / 'sasconfig' / 'Lev1' / 'example.cfg'
    content.parent.mkdir(parents=True)
    content.write_text('original\n')
    manifest = root.parent / 'UNIVERSAL_BASELINE_CLOSED.sha256'
    manifest.write_text(hashlib.sha256(b'original\n').hexdigest() + '  sasconfig/Lev1/example.cfg\n')
    content.write_text('changed\n')
    with pytest.raises(ValueError, match='hash mismatch'):
        validate(root)
