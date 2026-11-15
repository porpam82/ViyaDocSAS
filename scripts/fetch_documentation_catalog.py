"""Fetch a new SAS release catalogue for review; never overwrite an existing file."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists. Choose a new file and review it before installation.')
    catalog = {'retrieved_at': datetime.now(timezone.utc).isoformat(), 'collections': {}}
    for collection in ('sasadmincdc', 'itopscdc'):
        url = f'https://go.documentation.sas.com/api/collections/{collection}/versions?locale=en'
        with urlopen(url, timeout=30) as response:
            assert response.status == 200, 'SAS catalogue request did not succeed.'
            raw = response.read()
        versions = [{k: item[k] for k in ('version', 'softwareVersion', 'lts', 'versionGroup')}
                    for item in json.loads(raw) if item.get('versionGroup') == 'Viya4'
                    and not item.get('omit') and not item.get('hide')]
        assert versions and all(re.fullmatch(r'v_\d+(?:LTS)?', v['version']) and isinstance(v['lts'], bool) for v in versions)
        assert len({v['softwareVersion'] for v in versions}) == len(versions), 'Ambiguous SAS release mapping.'
        catalog['collections'][collection] = {'source': url, 'source_sha256': hashlib.sha256(raw).hexdigest(), 'versions': versions}
    with args.output.open('x') as output:
        output.write(json.dumps(catalog, indent=2) + '\n')
    print(f'Wrote verified catalogue to {args.output}; review before replacing app/platforms/viya4/assets/sas-documentation-catalog.json.')


if __name__ == '__main__':
    main()
