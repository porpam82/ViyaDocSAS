"""An exclusion's bounded controller input is hashed without copying scripts."""
import hashlib

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import package, run, tools_path


@pytest.mark.parametrize('mode', ['extracts', 'original'])
def test_controller_hash_is_the_classification_snapshot_without_raw_contents(tmp_path, mode):
    config = tmp_path / 'Synthetic Level'
    generator = config / 'Web/Scripts/AppServer'
    controller = put(generator, 'appsrvconfig.sh',
                     '#!/bin/sh\nCLASSPATH=src/Config\n# PRIVATE_CONTROLLER_SENTINEL\n')
    put(generator, 'src/Config/current.properties', 'hostname=current.fixture.invalid\n')
    put(generator, 'src.2026-11-04-16.27.02/Config/old.properties', 'hostname=retained.fixture.invalid\n')
    digest = hashlib.sha256(controller.read_bytes()).hexdigest()
    result, output = run(tmp_path, '--offline', '--config-root', config, '--file-content', mode,
                         tools=tools_path(tmp_path, optional=('sha256sum',)))
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    rows = [r for r in records(directory / 'evidence/files.jsonl') if r['path'] == str(controller)]
    assert len(rows) == 1
    assert rows[0]['rule'] == 'discovery_classification_input'
    assert rows[0]['sha256'] == digest
    assert rows[0]['status'] == 'completed'
    assert rows[0]['collected_content'] is None and rows[0]['original_content'] is None
    assert not any(b'PRIVATE_CONTROLLER_SENTINEL' in p.read_bytes() for p in directory.rglob('*') if p.is_file())
    assert hashlib.sha256(controller.read_bytes()).hexdigest() == digest


def test_missing_hash_tool_does_not_claim_hashed_classification_proof(tmp_path):
    config = tmp_path / 'Synthetic Level'
    generator = config / 'Web/Scripts/AppServer'
    controller = put(generator, 'appsrvconfig.sh', '#!/bin/sh\nCLASSPATH=src/Config\n')
    put(generator, 'src/Config/current.properties', 'hostname=current.fixture.invalid\n')
    put(generator, 'src.2026-11-04-16.27.02/Config/old.properties', 'hostname=retained.fixture.invalid\n')
    result, output = run(tmp_path, '--offline', '--config-root', config)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    row = next(r for r in records(directory / 'evidence/files.jsonl') if r['path'] == str(controller))
    assert row['sha256'] is None and row['status'] == 'partial'
    assert row['reason'] == 'classification_input_hash_unavailable'
