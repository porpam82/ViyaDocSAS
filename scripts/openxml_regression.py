#!/usr/bin/env python3
"""Generate synthetic reports, then require zero Microsoft Open XML SDK errors.

Development/release only. Build scripts/openxml/Validator.csproj first. Input
fixtures are synthetic; this command never discovers or collects an installation.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def paginated_cases(output, bundle, manifest):
    """Include the saved report after both Writer measurements and a separate review."""
    from app.platforms.sas94.report import generate_report
    from app.platforms.sas94.word_review import review
    final = output / 'sas94-paginated.docx'
    reviewed = output / 'sas94-reviewed.docx'
    result = generate_report(bundle, final, identity_manifest=manifest, identity_environment='TEST',
                             require_pagination=True)
    if not result['validation']['page_fields']['cached_page_numbers_verified']:
        raise RuntimeError('SAS 9.4 pagination was not verified')
    review(final, reviewed)
    return final, reviewed


def generate_cases(output):
    from app.platforms.sas94.report import generate_report
    from app.platforms.viya4.collector import extract
    from app.platforms.viya4.report import generate
    from tests.support import package_bytes
    from tests.test_sas94_multihost_word import installation
    from tests.test_sas94_product_folder_contract import registry_bundle
    documents = []
    for count in (1, 5):
        bundle, manifest = installation(output / f'sas94-hosts-{count}-sources', count)
        for iteration in (1, 2):
            path = output / f'sas94-hosts-{count}-run-{iteration}.docx'
            generate_report(bundle, path, identity_manifest=manifest, identity_environment='TEST')
            documents.append(path)
        if count == 1:
            documents.extend(paginated_cases(output, bundle, manifest))
    for size in (0, 150):
        entries = [(str(index), f'Synthetic component {index:03d} — A&B',
                    '/synthetic/SASHome/' + 'long-segment/' * 15 + f'component-{index:03d}')
                   for index in range(size)]
        bundle = registry_bundle(output / f'sas94-inventory-{size}-source', entries=entries)
        path = output / f'sas94-inventory-{size}.docx'
        generate_report(bundle, path)
        documents.append(path)
    archive = output / 'viya-synthetic.tgz'
    archive.write_bytes(package_bytes())
    for iteration in (1, 2):
        path = output / f'viya-run-{iteration}.docx'
        generate(extract(archive), {}, path)
        documents.append(path)
    for detailed in (False,True):
        data=extract(archive)
        labels=[f'CODE{index} Synthetic Product {index} (PRODNUM{index:03d})' if detailed
                else f'Synthetic product {index}' for index in range(250)]
        labels.append('Unicode — '+('long product description '*45))
        data['facts']['software.products']={'value':'\n'.join(labels),
                                            'source':'synthetic-licence','status':'observed'}
        path=output / ('viya-products-detailed.docx' if detailed else 'viya-products-simple.docx')
        generate(data,{},path)
        documents.append(path)
    return documents


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--validator', type=Path, required=True)
    parser.add_argument('--dotnet', default='dotnet')
    args = parser.parse_args()
    os.umask(0o077)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    results = []
    for document in generate_cases(output):
        digest = hashlib.sha256(document.read_bytes()).hexdigest()
        for target in ('Office2010', 'Microsoft365'):
            result = output / (document.stem + '-' + target + '.json')
            command = [args.dotnet, str(args.validator.resolve()), str(document), str(result), target]
            run = subprocess.run(command, check=False)
            if run.returncode not in (0, 1) or not result.is_file():
                raise RuntimeError('Microsoft SDK validator did not complete')
            record = json.loads(result.read_text())
            if record['sha256'] != digest or not record['source_unchanged']:
                raise RuntimeError('Microsoft SDK validation input changed')
            results.append({'document': document.name, 'target': target,
                            'sha256': digest, 'errors': record['error_count'],
                            'passed': run.returncode == 0 and record['error_count'] == 0})
    report = {'schema': 'synthetic-openxml-release-gate-v1',
              'passed': all(result['passed'] for result in results),
              'native_microsoft_word_tested': False, 'results': results}
    (output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'passed': report['passed'], 'checks': len(results),
                      'native_microsoft_word_tested': False}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
