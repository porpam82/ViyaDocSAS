"""Cheap name rejection cannot remove an authoritative catalog source."""
import csv
import os
import shlex
import subprocess

from tests.test_sas94_shell_entry import ROOT


def test_every_non_system_catalog_path_remains_candidate_with_matching_root():
    collector = ROOT / 'collectors/sas94'
    selected = []
    for row in csv.DictReader((collector / 'file_catalog.tsv').open(), delimiter='\t'):
        if not row.get('id') or row['id'].startswith('#') or row['root'] in {'system', 'plan'}:
            continue
        # Representative literal paths with wildcard segments still obey the
        # candidate family's syntax. Wildcards never become shell code.
        path = '/fixture/' + row['pattern'].replace('*', 'fixture').replace('?', 'x')
        selected.append((row['root'], path, row['id']))
    # Known catalog rows may intentionally point to prohibited credential stores;
    # those are not made eligible by a performance prefilter.
    script = '. ' + shlex.quote(str(collector / 'discovery_sas94.sh')) + '\n'
    for kind, path, rule in selected:
        script += 'dscan_kind=' + shlex.quote(kind) + '\n'
        script += 'if discovery_report_candidate ' + shlex.quote(path) + '; then printf "yes\\n"; else printf "no\\n"; fi\n'
    result = subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True, check=True,
                            env={**os.environ, 'LC_ALL': 'C'})
    rejected = [rule for (_, _, rule), line in zip(selected, result.stdout.splitlines()) if line != 'yes']
    assert not rejected, ', '.join(rejected)


def test_irrelevant_distribution_suffixes_require_no_case_conversion():
    script = '. ' + shlex.quote(str(ROOT / 'collectors/sas94/discovery_sas94.sh')) + '\n'
    script += 'tr() { exit 99; }\ndiscovery_lower_path() { exit 98; }\n'
    for name in ['Checksum.groovy', 'sample.py', 'asset.jar', 'table.sas7bdat', 'query.sas', 'page.html']:
        script += 'if discovery_report_candidate ' + shlex.quote('/fixture/' + name) + '; then exit 4; fi\n'
    script += 'exit 0\n'
    subprocess.run(['/bin/sh'], input=script, text=True, capture_output=True, check=True)
