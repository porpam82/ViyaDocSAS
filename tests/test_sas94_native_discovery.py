"""Native names remain bounded input to the existing trusted discovery policy."""
import csv
from pathlib import Path
import shlex
import shutil

import pytest

from tests.test_sas94_allinone_discovery import put, records
from tests.test_sas94_shell_entry import ROOT, package, run, tools_path


def inventory(directory):
    return {row['path']: (row['rule'], row['status'])
            for row in records(directory / 'evidence/files.jsonl')}


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_native_and_portable_keep_authoritative_catalog_nested_receipts_and_custom_views(tmp_path, content):
    home = tmp_path / "SAS Home's literal $(not-executed)"
    expected = set()
    with (ROOT / 'collectors/sas94/file_catalog.tsv').open() as source:
        for row in csv.DictReader(source, delimiter='\t'):
            if row.get('root') != 'sas_home':
                continue
            relative = row['pattern'].replace('*', 'fixture').replace('?', 'x')
            expected.add(str(put(home, relative, 'fixture=true\n')))
    expected.add(str(put(home, 'Nested/Receipts/Current/install.properties', 'hostname=nested.fixture.invalid\n')))
    expected.add(str(put(home, 'Custom/WorkspaceServer/sasv9.cfg', '-MEMSIZE 4G\n')))
    expected.add(str(put(home, 'Custom/Deep/installer.responsefile', 'CONFIGURATION_LEVEL=Lev8\n')))
    custom = tmp_path / 'Separate Custom Runtime'
    expected.add(str(put(custom, 'Runtime/service.xml', '<Server port="8543"/>\n')))
    put(home, 'Distribution/Unused/page.xml', '<html/>\n')
    snapshots = []
    for label, native in [('native', True), ('portable', False)]:
        workspace = tmp_path / label
        workspace.mkdir()
        tools = tools_path(workspace)
        if not native:
            (tools / 'find').unlink()
            (tools / 'find').write_text('#!/bin/sh\ncase $1 in */discovery-find-probe) exit 2;; esac\nexec '
                                        + shlex.quote(shutil.which('find')) + ' "$@"\n')
            (tools / 'find').chmod(0o700)
        result, output = run(workspace, '--offline', '--sas-home', home, '--additional', custom,
                             '--file-content', content, '--scan-seconds', '20', tools=tools)
        assert result.returncode == 0, result.stderr
        directory, _, _ = package(output)
        current = inventory(directory)
        assert expected <= current.keys()
        assert not any(path.endswith('/Unused/page.xml') for path in current)
        events = records(directory / 'validation/events.jsonl')
        assert any(row.get('detail') == 'native_sas_home_name_discovery_completed' for row in events) == native
        snapshots.append(current)
    assert snapshots[0] == snapshots[1]
    assert not (tmp_path / 'not-executed').exists()


def test_native_rejects_control_names_and_symlinks_without_interpreting_paths(tmp_path):
    home = tmp_path / 'SAS Home'
    safe = put(home, 'Nested/install.properties', 'hostname=safe.fixture.invalid\n')
    outside = put(tmp_path, 'outside/install.properties', 'hostname=MUST_NOT_USE_SYMLINK\n')
    (home / 'link').symlink_to(outside.parent, target_is_directory=True)
    for byte in ['\n', '\t', '\r', '\x01']:
        put(home, 'bad' + byte + '/install.properties', 'hostname=MUST_NOT_USE_CONTROL_NAME\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home)
    assert result.returncode == 0, result.stderr
    directory, _, bundle = package(output)
    assert str(safe) in inventory(directory)
    assert str(outside) not in inventory(directory)
    assert not any('MUST_NOT_USE' in path.read_text() for path in directory.rglob('*') if path.is_file())
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('detail', '').startswith('native_unsafe_names_excluded=') for row in events)
    assert any(row.get('source') == str(home / 'link') and row.get('detail') == 'unsafe_path_or_symlink' for row in events)


@pytest.mark.parametrize('failure', ['unsupported', 'nonzero', 'timeout'])
def test_native_failure_remains_visible_and_portable_fallback_preserves_inputs(tmp_path, failure):
    home = tmp_path / 'SAS Home'
    source = put(home, 'install.properties', 'hostname=fallback.fixture.invalid\n')
    tools = tools_path(tmp_path)
    real_find = shutil.which('find')
    (tools / 'find').unlink()
    script = '#!/bin/sh\n'
    if failure == 'unsupported':
        script += 'case $1 in */discovery-find-probe) exit 2;; esac\n'
    else:
        script += 'if [ "$1" = ' + shlex.quote(str(home)) + ' ]; then\n'
        script += 'exit 7\n' if failure == 'nonzero' else 'sleep 5\nexit 0\n'
        script += 'fi\n'
    script += 'exec ' + shlex.quote(real_find) + ' "$@"\n'
    (tools / 'find').write_text(script)
    (tools / 'find').chmod(0o700)
    # The nonzero/unsupported scenarios test successful fallback, not its speed
    # on a contended CI worker. Keep the separate timeout scenario at one second.
    budget = '1' if failure == 'timeout' else '10'
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--scan-seconds', budget, tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    events = records(directory / 'validation/events.jsonl')
    assert not any(row.get('detail') == 'native_sas_home_name_discovery_completed' for row in events)
    if failure != 'timeout':
        assert str(source) in inventory(directory)
    if failure != 'unsupported':
        assert any(row.get('detail', '').startswith('native_name_discovery_incomplete_exit_') and
                   row['status'] == 'partial' for row in events)
        if failure == 'nonzero':
            assert any(row.get('detail') == 'native_name_discovery_incomplete_exit_7' for row in events)
    else:
        assert not any(row['status']=='failed' for row in events)
        assert any(row.get('detail')=='native_finder_unsupported_portable_fallback' for row in events)
    if failure == 'timeout':
        assert any(row.get('detail') == 'active_scan_time_limit' for row in events)


def test_native_depth_limit_does_not_claim_unvisited_required_configuration(tmp_path):
    home = tmp_path / 'SAS Home'
    missing = put(home, 'Custom/A/B/C/install.properties', 'hostname=deep.fixture.invalid\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--max-depth', '2')
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert str(missing) not in inventory(directory)
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('source') == str(home / 'Custom/A/B') and row.get('detail') == 'depth_limit'
               and row['status'] == 'partial' for row in events)


def test_native_index_and_selected_entry_limits_remain_explicit(tmp_path):
    home = tmp_path/'SAS Home'
    for index in range(35):
        put(home, f'Product{index:03d}/Nested/install.properties', 'hostname=bounded.fixture.invalid\n')
    for label, bounds, expected in [
            ('bytes', ['--max-file-bytes','1024'], {'native_name_index_byte_limit','native_name_discovery_incomplete_exit_124'}),
            ('entries', ['--max-files','5'], {'entry_limit'})]:
        workspace = tmp_path/label
        workspace.mkdir()
        result, output = run(workspace, '--offline', '--sas-home', home, *bounds)
        assert result.returncode == 0, result.stderr
        directory, _, _ = package(output)
        events = records(directory/'validation/events.jsonl')
        assert any(row.get('detail') in expected and row['status']=='partial' for row in events)
        assert not any(row.get('detail')=='native_sas_home_name_discovery_completed' for row in events)


def test_native_directory_index_preserves_late_receipt_without_spending_entry_budget_on_assets(tmp_path):
    home = tmp_path/'SAS Home'
    for index in range(1500):
        (home/f'Distribution/assets{index:04d}/icons').mkdir(parents=True)
    receipt = put(home, 'ZReceipt/Nested/install.properties', 'hostname=late.fixture.invalid\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--max-files', '30', '--scan-seconds', '5')
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert inventory(directory)[str(receipt)][1]=='completed'
    events = records(directory/'validation/events.jsonl')
    assert any(row.get('detail')=='native_sas_home_name_discovery_completed' for row in events)
    assert not any(row.get('detail') in {'entry_limit','active_scan_time_limit'} for row in events)


def test_config_only_discovery_does_not_probe_unused_native_finder(tmp_path):
    config=tmp_path/'Level'
    source=put(config,'SASApp/WorkspaceServer/sasv9.cfg','-MEMSIZE 4G\n')
    result,output=run(tmp_path,'--offline','--config-root',config)
    assert result.returncode==0,result.stderr
    directory,_,_=package(output)
    assert str(source) in inventory(directory)
    assert not any(row.get('probe','').startswith('discovery_find') for row in records(directory/'validation/events.jsonl'))


@pytest.mark.parametrize('content',['extracts','original'])
def test_native_prunes_known_snapshot_before_touching_unreadable_payload_names(tmp_path,content):
    home=tmp_path/'SAS Home'
    snapshot=home/'Lev1/Backup/Vault/2026-11-01T01_00_00'
    unreadable=snapshot/'content/UNNECESSARY_PAYLOAD_NAMES'
    put(unreadable,'install.properties','hostname=MUST_NOT_READ_SNAPSHOT\n')
    current=put(home,'install.properties','hostname=current.fixture.invalid\n')
    unreadable.chmod(0)
    try:
        result,output=run(tmp_path,'--offline','--sas-home',home,'--file-content',content)
    finally:
        unreadable.chmod(0o700)
    assert result.returncode==0,result.stderr
    directory,_,_=package(output)
    assert str(current) in inventory(directory)
    events=records(directory/'validation/events.jsonl')
    assert any(row.get('detail')=='native_sas_home_name_discovery_completed' for row in events)
    assert not any(row['status']=='failed' for row in events)
    assert not any(b'UNNECESSARY_PAYLOAD_NAMES' in path.read_bytes() for path in directory.rglob('*') if path.is_file())


@pytest.mark.parametrize('view',['additional','sas_home'])
def test_overlapping_home_view_keeps_shared_budget_and_late_generic_configuration(tmp_path,view):
    home=tmp_path/'SAS Home'
    for index in range(5):
        put(home,f'Receipts/{index}.response','CONFIGURATION_LEVEL=Lev8\n')
    required=put(home,'ZZ/active.properties' if view=='additional' else 'ZZ/install.properties','hostname=active.fixture.invalid\n')
    option,root=('--additional',home) if view=='additional' else ('--sas-home',home/'Receipts')
    result,output=run(tmp_path,'--offline','--sas-home',home,option,root,'--max-files','10')
    assert result.returncode==0,result.stderr
    directory,_,_=package(output)
    assert str(required) in inventory(directory)
    events=records(directory/'validation/events.jsonl')
    assert not any(row.get('detail') == 'entry_limit' for row in events)
    assert any(row.get('detail') == 'native_sas_home_name_discovery_completed' for row in events) == (view == 'sas_home')
    if view == 'additional':
        assert any(row.get('detail','').startswith('overlapping_directory_enumerations_reused=') and
                   int(row['detail'].split('=')[1])>0 for row in events)
    else:
        assert any(row.get('detail') == 'native_nested_root_views_deferred=1' for row in events)


@pytest.mark.parametrize('content', ['extracts', 'original'])
def test_nested_nls_view_preserves_native_home_and_generic_configuration_with_unique_budget(tmp_path, content):
    home = tmp_path / 'SAS Home'
    nested = home / 'SASFoundation/9.4/nls'
    expected = {str(put(home, 'install.properties', 'hostname=current.fixture.invalid\n'))}
    for index in range(5):
        expected.add(str(put(nested, f'Receipts/{index}.response', 'CONFIGURATION_LEVEL=Lev8\n')))
    expected.add(str(put(nested, 'ZZ/active.properties', 'hostname=nested.fixture.invalid\n')))
    expected.add(str(put(nested, 'ZZ/runtime.xml', '<Server port="8543"/>\n')))
    for index in range(350):
        (home / f'Distribution/assets{index:04d}/icons').mkdir(parents=True)
    # Thirteen discovered entries plus the two seeded roots also consume the
    # classifier's unique-path budget. The vendor asset names consume neither.
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--additional', nested,
                         '--max-files', '15', '--file-content', content, '--scan-seconds', '10')
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    current = inventory(directory)
    assert expected <= current.keys()
    assert current[str(nested / 'ZZ/runtime.xml')][0] == 'discovery_basename_xml'
    summary = next(row['value'] for row in records(directory / 'collection/sas_configuration/components.jsonl')
                   if row['key'] == 'sas.discovery.summary')
    assert summary['entries'] == 15
    assert summary['entries_omitted'] == 0
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('detail') == 'native_sas_home_name_discovery_completed' and
               row.get('source') == str(home) for row in events)
    assert any(row.get('detail') == 'native_nested_root_views_deferred=1' for row in events)
    assert not any(row.get('detail') in {'entry_limit', 'active_scan_time_limit'} for row in events)
    # Completion of the narrow home index must never hide the portable NLS scan.
    scans = (directory / 'reports/discovery-directory-scans.txt').read_text().splitlines()[1:]
    assert any(row.split('\t')[0] == str(nested / 'ZZ') for row in scans)
    assert not any(row.split('\t')[0] == str(home) for row in scans)
    if content == 'original':
        with (directory / 'gerados/descoberta/observations.tsv').open() as source:
            observations = list(csv.reader(source, delimiter='\t'))
        assert len({row[4] for row in observations if row[0] == 'entry'}) == 15
        receipt = str(nested / 'Receipts/0.response')
        views = {(row[1], row[2]) for row in observations if row[0] == 'entry' and row[4] == receipt}
        assert views == {('sas_home', str(home)), ('additional', str(nested))}
        names = (directory / 'gerados/descoberta/entries.nul').read_bytes().split(b'\0')
        assert names.count(receipt.encode()) == 1


def test_nested_native_prune_treats_all_glob_characters_as_literal(tmp_path):
    home = tmp_path / 'SAS Home'
    selected = []
    required = set()
    for name, sibling in [('nls*', 'nls-star-sibling'), ('nls?', 'nlsx'),
                          ('nls[ab]', 'nlsa'), ('nls]x', 'nls]other'),
                          ('nls\\x', 'nlsx-sibling')]:
        nested = home / name
        selected += ['--additional', nested]
        required.add(str(put(nested, 'active.properties', 'hostname=nested.fixture.invalid\n')))
        required.add(str(put(home / sibling, 'install.properties', 'hostname=sibling.fixture.invalid\n')))
    result, output = run(tmp_path, '--offline', '--sas-home', home, *selected)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert required <= inventory(directory).keys()
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('detail') == 'native_sas_home_name_discovery_completed' for row in events)
    assert any(row.get('detail') == 'native_nested_root_views_deferred=5' for row in events)


@pytest.mark.parametrize('relation', ['equal', 'ancestor'])
def test_equal_or_ancestor_generic_root_retains_portable_home_catalog_views(tmp_path, relation):
    outer = tmp_path / 'Selected Root'
    home = outer if relation == 'equal' else outer / 'SAS Home'
    required = put(home, 'Custom/runtime.xml', '<Server port="8543"/>\n')
    receipt = put(home, 'install.properties', 'hostname=current.fixture.invalid\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--additional', outer)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert {str(required), str(receipt)} <= inventory(directory).keys()
    events = records(directory / 'validation/events.jsonl')
    assert not any(row.get('detail') == 'native_sas_home_name_discovery_completed' for row in events)


def test_native_home_completion_does_not_claim_nested_portable_subtree_completion(tmp_path):
    home = tmp_path / 'SAS Home'
    nested = home / 'SASFoundation/9.4/nls'
    required = put(nested, 'active.properties', 'hostname=current.fixture.invalid\n')
    missing = put(nested, 'A/B/C/runtime.properties', 'hostname=deep.fixture.invalid\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--additional', nested,
                         '--max-depth', '1')
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert str(required) in inventory(directory)
    assert str(missing) not in inventory(directory)
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('detail') == 'native_sas_home_name_discovery_completed' for row in events)
    assert any(row.get('source') == str(nested / 'A/B') and row.get('detail') == 'depth_limit' and
               row['status'] == 'partial' for row in events)


@pytest.mark.parametrize('content', ['extracts', 'original'])
@pytest.mark.parametrize('name', ['old', 'OLD'])
def test_native_prunes_webserver_ssl_old_before_enumerating_payload(tmp_path, content, name):
    home = tmp_path / 'SAS Home'
    boundary = home / 'Lev1/Web/WebServer/ssl' / name
    unreadable = boundary / 'UNNECESSARY_SSL_PAYLOAD_NAMES'
    put(unreadable, 'install.properties', 'hostname=MUST_NOT_READ_SSL_HISTORY\n')
    current = put(home, 'install.properties', 'hostname=current.fixture.invalid\n')
    active_old = put(home, 'Custom/old/install.properties', 'hostname=active.fixture.invalid\n')
    unreadable.chmod(0)
    try:
        result, output = run(tmp_path, '--offline', '--sas-home', home, '--file-content', content)
    finally:
        unreadable.chmod(0o700)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert {str(current), str(active_old)} <= inventory(directory).keys()
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('detail') == 'native_sas_home_name_discovery_completed' for row in events)
    assert any(row.get('source') == str(boundary) and
               row.get('detail') == 'historical_candidate_subtree_not_inspected' for row in events)
    assert not any(row['status'] == 'failed' for row in events)
    assert not any(b'UNNECESSARY_SSL_PAYLOAD_NAMES' in path.read_bytes()
                   for path in directory.rglob('*') if path.is_file())


def proven_boundary(home, family):
    """Small structural contracts; no original vendor or customer bytes."""
    preserved = [put(home, 'install.properties', 'hostname=current.fixture.invalid\n')]
    if family == 'assets':
        app = home / 'SASLineageMidTier/3.5/Static/wars/sas.dm.lineage'
        boundary = app / 'resources'
        proofs = [put(boundary, 'buildInfo.config', 'serviceId=graph-ltjslib\nbuildInfo.version=1\n')]
        preserved.append(put(app, 'WEB-INF/classes/log4j2.xml', '<Configuration/>\n'))
    elif family == 'themes':
        app = home / 'SASHTMLApplicationThemes/5.4/Static/HTMLThemeDesigner/wars/sas.htmlthemedesigner'
        boundary = app / 'themeContent'
        proofs = [put(boundary, 'libraryList.txt', 'themeContent/fixture/sap/ui/core\n')]
        preserved.append(put(app, 'WEB-INF/classes/log4j2.xml', '<Configuration/>\n'))
    elif family == 'installer':
        product = home / 'SASFoundation/9.4'
        retained = product / 'installs/base_lax_9.4_M9'
        boundary = retained / 'SASHome/en/SASFoundation/9.4'
        proofs = [put(retained, 'Metadata/en/product.xml', '<!--\n<prodPkg software_code="other" lang="en"/>\n-->\n'
                      '<prodPkg software_code="base" lang="en"></prodPkg>\n'),
                  put(retained, 'Metadata/en/install.xml', '<project mode="uninstall">\n'
                      '<!-- <extract filename="comment.xml" home="${ProductHome}"/> -->\n'
                      '<extract filename="other.xml" home="${VJRHome}"/>\n<target name="install">\n'
                      '<extract filename="base_gen.xml" home="${ProductHome}" source="gen"/>\n'
                      '</target></project>\n')]
        preserved += [put(product, 'sasv9.cfg', '-MEMSIZE 4G\n'),
                      put(retained, 'Metadata/en/install.properties', 'hostname=receipt.fixture.invalid\n')]
    else:
        gate = home / 'SASDeploymentManager/9.4/products/cfgwizard__123__prt__xx__sp0__1/Utilities/contrib/gate'
        boundary = gate / 'src'
        proofs = [put(boundary, 'com/sas/gate/CodeAccessor.groovy', 'package com.sas.gate\nclass CodeAccessor {}\n'),
                  put(gate, 'invoketarget.xml', '<project>\n<!-- org.codehaus.groovy.ant.Groovy -->\n'
                      '<taskdef classname="org.codehaus.groovy.ant.Groovy"/>\n'
                      '<groovy>fixture</groovy></project>\n')]
        preserved.append(put(gate, 'test/install.properties', 'hostname=control.fixture.invalid\n'))
    return boundary, proofs, preserved


def native_tools(workspace, native, *, hashing=True):
    tools = tools_path(workspace, optional=('sha256sum',) if hashing else ())
    if not native:
        (tools / 'find').unlink()
        (tools / 'find').write_text('#!/bin/sh\ncase $1 in */discovery-find-probe) exit 2;; esac\nexec '
                                   + shlex.quote(shutil.which('find')) + ' "$@"\n')
        (tools / 'find').chmod(0o700)
    return tools


@pytest.mark.parametrize('family', ['assets', 'themes', 'installer', 'gate'])
@pytest.mark.parametrize('native', [True, False])
def test_verified_boundaries_prune_before_unreadable_payload_and_keep_current_sources(tmp_path, family, native):
    home = tmp_path / 'SAS Home'
    boundary, proofs, preserved = proven_boundary(home, family)
    blocked = boundary / 'UNNECESSARY_PROVEN_PAYLOAD'
    put(blocked, 'install.properties', 'hostname=MUST_NOT_READ_PAYLOAD\n')
    blocked.chmod(0)
    try:
        result, output = run(tmp_path, '--offline', '--sas-home', home, '--file-content', 'original',
                             '--max-depth', '16', '--scan-seconds', '20', tools=native_tools(tmp_path, native))
    finally:
        blocked.chmod(0o700)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert {str(path) for path in preserved} <= inventory(directory).keys()
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('source') == str(boundary) and row.get('detail') == 'reference_subtree_not_inspected' for row in events)
    assert not any(row['status'] == 'failed' for row in events)
    assert any(row.get('detail') == 'native_sas_home_name_discovery_completed' for row in events) == native
    assert not any(b'UNNECESSARY_PROVEN_PAYLOAD' in path.read_bytes()
                   for path in directory.rglob('*') if path.is_file())
    with (directory / 'reports/discovery-boundary-proofs.txt').open() as source:
        evidence = list(csv.DictReader(source, delimiter='\t'))
    import hashlib
    for proof in proofs:
        row = next(row for row in evidence if row['Proof source'] == str(proof))
        assert row['Boundary'] == str(boundary)
        assert row['SHA-256'] == hashlib.sha256(proof.read_bytes()).hexdigest()
        assert int(row['Line']) > 0
        selected = proof.read_text().splitlines()[int(row['Line']) - 1]
        assert '<!--' not in selected
        if proof.name == 'product.xml':
            assert 'software_code="base"' in selected
        elif proof.name == 'install.xml':
            assert 'home="${ProductHome}"' in selected
        elif proof.name == 'invoketarget.xml':
            assert selected.startswith('<taskdef ')


@pytest.mark.parametrize('native', [True, False])
@pytest.mark.parametrize('failure', ['missing', 'conflicting', 'oversize', 'missing_hash', 'symlink', 'changed'])
def test_unverified_boundary_proof_retains_current_candidates_visibly(tmp_path, native, failure):
    home = tmp_path / 'SAS Home'
    boundary, proofs, _ = proven_boundary(home, 'assets')
    proof = proofs[0]
    required = put(boundary, 'install.properties', 'hostname=retain.fixture.invalid\n')
    tools = native_tools(tmp_path, native, hashing=failure != 'missing_hash')
    if failure == 'missing':
        proof.unlink()
    elif failure == 'conflicting':
        proof.write_text('serviceId=graph-ltjslib\nserviceId=custom-runtime\n')
    elif failure == 'oversize':
        proof.write_text('serviceId=graph-ltjslib\n#' + 'x' * 65536)
    elif failure == 'symlink':
        proof.unlink()
        outside = put(tmp_path, 'outside-build-info', 'serviceId=graph-ltjslib\n')
        proof.symlink_to(outside)
    elif failure == 'changed':
        (tools / 'sha256sum').unlink()
        marker = tmp_path / 'proof-mutation-observed'
        (tools / 'sha256sum').write_text('#!/bin/sh\nproof_input=$(' + shlex.quote(shutil.which('readlink')) +
            ' /proc/self/fd/0)\ncase "$proof_input" in */discovery-classifier-snapshot)\nif [ ! -f ' +
            shlex.quote(str(marker)) + ' ]; then\nproof_digest=$(' + shlex.quote(shutil.which('sha256sum')) +
            ')\nprintf "serviceId=changed-runtime\\n" > ' + shlex.quote(str(proof)) + '\n: > ' +
            shlex.quote(str(marker)) + '\nprintf "%s\\n" "$proof_digest"\nexit 0\nfi;;\nesac\nexec ' +
            shlex.quote(shutil.which('sha256sum')) + ' "$@"\n')
        (tools / 'sha256sum').chmod(0o700)
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--scan-seconds', '20', tools=tools)
    assert result.returncode == 0, result.stderr
    if failure == 'changed':
        assert marker.is_file()
    directory, _, _ = package(output)
    assert str(required) in inventory(directory)
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('source') == str(boundary) and row.get('detail') == 'reference_boundary_proof_unavailable_or_unverified'
               and row['status'] == 'partial' for row in events)
    assert not any(row.get('source') == str(boundary) and row.get('detail') == 'reference_subtree_not_inspected' for row in events)


@pytest.mark.parametrize('family', ['assets', 'installer', 'gate'])
@pytest.mark.parametrize('native', [True, False])
def test_explicit_descendant_overrides_verified_boundary_and_keeps_all_catalog_views(tmp_path, family, native):
    home = tmp_path / 'SAS Home'
    boundary, _, _ = proven_boundary(home, family)
    selected = boundary / 'Selected Current'
    required = put(selected, 'runtime.properties', 'hostname=explicit.fixture.invalid\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--additional', selected,
                         '--max-depth', '16', '--scan-seconds', '20', tools=native_tools(tmp_path, native))
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert inventory(directory)[str(required)][0] == 'additional_properties'
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('source') == str(boundary) and
               row.get('detail') == 'reference_boundary_retained_explicit_or_runtime_reference' for row in events)
    assert not any(row.get('source') == str(boundary) and row.get('detail') == 'reference_subtree_not_inspected' for row in events)


@pytest.mark.parametrize('native', [True, False])
@pytest.mark.parametrize('invalid', ['malformed', 'wrong_product', 'wrong_locale'])
def test_installer_boundary_requires_valid_xml_for_its_own_package(tmp_path, native, invalid):
    home = tmp_path / 'SAS Home'
    boundary, proofs, _ = proven_boundary(home, 'installer')
    required = put(boundary, 'install.properties', 'hostname=retain.fixture.invalid\n')
    if invalid == 'malformed':
        proofs[1].write_text('<project mode="uninstall"><extract filename="base.xml" home="${ProductHome}"/>\n')
    else:
        proofs[0].write_text('<prodPkg software_code="' + ('other' if invalid == 'wrong_product' else 'base') +
                            '" lang="' + ('fr' if invalid == 'wrong_locale' else 'en') + '"></prodPkg>\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--max-depth', '16',
                         '--scan-seconds', '20', tools=native_tools(tmp_path, native))
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert str(required) in inventory(directory)
    assert any(row.get('source') == str(boundary) and row.get('detail') == 'reference_boundary_proof_unavailable_or_unverified'
               for row in records(directory / 'validation/events.jsonl'))


@pytest.mark.parametrize('native', [True, False])
def test_studio_proof_prunes_only_declared_libraries_and_registered_test_targets(tmp_path, native):
    home = tmp_path / 'SAS Home'
    app = home / 'SASStudioMidTier/3.83/Static/wars/sas.sasstudio'
    js = app / 'resources/js'
    put(js, 'profiles/sasstudio.profile.js', '''var profile = {
layerOptimize: 'shrinksafe',
packages:[
{
name: "com",
location: "./content1/resources/js/com",
}, {
name: "studio",
location: "./content1/resources/js/studio",
}, {
name: "dojo",
location: "../dojo/dojo1.17.3/dojo",
destLocation: "dojo/dojo",
}]
};
''')
    put(js, 'test/alltests.js', 'define(["doh/runner", "test/com/sas/dm/common/util/StringTests"], function(doh) {\n'
        'doh.registerUrl("Widget", require.toUrl("test/com/sas/dm/common/components/Widget.html"));\n});\n')
    excluded = ['com', 'studio', 'dojo/dojo', 'test/com/sas/dm/common/util', 'test/com/sas/dm/common/components']
    for name in excluded:
        put(js / name, 'deep/install.properties', 'hostname=MUST_NOT_USE_UI_SOURCE\n')
    kept = [put(js, 'custom/install.properties', 'hostname=custom.fixture.invalid\n'),
            put(js, 'dojo/unlisted/install.properties', 'hostname=unlisted.fixture.invalid\n'),
            put(js, 'test/other/install.properties', 'hostname=other.fixture.invalid\n'),
            put(app, 'resources/sas/install.properties', 'hostname=resource.fixture.invalid\n'),
            put(app, 'WEB-INF/classes/log4j2.xml', '<Configuration/>\n')]
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--max-depth', '16',
                         '--scan-seconds', '20', tools=native_tools(tmp_path, native))
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    current = inventory(directory)
    assert {str(path) for path in kept} <= current.keys()
    assert not any(str(js / name / 'deep/install.properties') in current for name in excluded)
    events = records(directory / 'validation/events.jsonl')
    boundaries = {row.get('source') for row in events if row.get('detail') == 'reference_subtree_not_inspected'}
    assert {str(js / name) for name in excluded} <= boundaries
    assert str(js) not in boundaries and str(js / 'test') not in boundaries


@pytest.mark.parametrize('native', [True, False])
def test_boundary_preparation_never_enumerates_a_linked_product_tree(tmp_path, native):
    home = tmp_path / 'SAS Home'
    home.mkdir()
    outside = tmp_path / 'outside'
    boundary, _, _ = proven_boundary(outside, 'assets')
    put(boundary, 'UNNECESSARY_LINKED_PAYLOAD/install.properties', 'hostname=MUST_NOT_USE_LINK\n')
    (home / 'SASLineageMidTier').symlink_to(outside / 'SASLineageMidTier', target_is_directory=True)
    current = put(home, 'install.properties', 'hostname=current.fixture.invalid\n')
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--file-content', 'original', tools=native_tools(tmp_path, native))
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert str(current) in inventory(directory)
    assert not any(b'UNNECESSARY_LINKED_PAYLOAD' in path.read_bytes()
                   for path in directory.rglob('*') if path.is_file())


def test_boundary_proof_work_consumes_the_same_root_time_budget(tmp_path):
    home = tmp_path / 'SAS Home'
    _, proofs, _ = proven_boundary(home, 'assets')
    tools = native_tools(tmp_path, True)
    marker = tmp_path / 'proof-delay-observed'
    (tools / 'sha256sum').unlink()
    (tools / 'sha256sum').write_text('#!/bin/sh\nproof_input=$(' + shlex.quote(shutil.which('readlink')) +
        ' /proc/self/fd/0)\ncase "$proof_input" in */discovery-classifier-snapshot)\nif [ ! -f ' +
        shlex.quote(str(marker)) + ' ]; then : > ' + shlex.quote(str(marker)) +
        '; sleep 2; fi;;\nesac\nexec ' + shlex.quote(shutil.which('sha256sum')) + ' "$@"\n')
    (tools / 'sha256sum').chmod(0o700)
    result, output = run(tmp_path, '--offline', '--sas-home', home, '--scan-seconds', '1', tools=tools)
    assert result.returncode == 0, result.stderr
    assert marker.is_file()
    directory, _, _ = package(output)
    events = records(directory / 'validation/events.jsonl')
    assert any(row.get('source') == str(home) and row.get('detail') == 'active_scan_time_limit' for row in events)
    assert not any(row.get('detail') == 'native_sas_home_name_discovery_completed' for row in events)


@pytest.mark.parametrize('native', [True, False])
def test_observed_service_reference_overrides_a_proven_boundary(tmp_path, native):
    home = tmp_path / 'SAS Home'
    boundary, _, _ = proven_boundary(home, 'assets')
    selected = boundary / 'Current'
    required = put(selected, 'runtime.properties', 'hostname=runtime.fixture.invalid\n')
    controller = put(home, 'Control/control.sh', '#!/bin/sh\ntouch MUST_NOT_EXECUTE\n')
    tools = native_tools(tmp_path, native)
    (tools / 'ps').unlink()
    (tools / 'ps').write_text('#!/bin/sh\nexit 0\n')
    (tools / 'ps').chmod(0o700)
    service = tools / 'systemctl'
    service.write_text('''#!/bin/sh
case $1 in
 list-unit-files|list-units) printf 'sas-fixture.service enabled\\n';;
 show)
  printf 'Id=sas-fixture.service\\nActiveState=active\\nWorkingDirectory=%s\\n' __WORKING__
  printf 'ExecStart={ path=%s ; argv[]=fixture ; }\\n' __EXE__;;
 *) exit 9;;
esac
'''.replace('__WORKING__', shlex.quote(str(selected))).replace('__EXE__', shlex.quote(str(controller))))
    service.chmod(0o700)
    result, output = run(tmp_path, '--skip-sas', '--sas-home', home, '--scan-seconds', '20', tools=tools)
    assert result.returncode == 0, result.stderr
    directory, _, _ = package(output)
    assert str(required) in inventory(directory)
    assert not (tmp_path / 'MUST_NOT_EXECUTE').exists()
    assert not any(row.get('source') == str(boundary) and row.get('detail') == 'reference_subtree_not_inspected'
                   for row in records(directory / 'validation/events.jsonl'))
