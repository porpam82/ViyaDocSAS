"""Maintainer utility: synchronize bounded SAS/AWK port property projections.

Run from the repository: .venv/bin/python -m scripts.sync_sas94_port_rules
Use --check in tests/CI. Generated client scripts remain POSIX Shell + SAS.
"""
from pathlib import Path
import argparse
from app.platforms.sas94.port_rules import sas_projection, awk_projection

ROOT = Path(__file__).resolve().parents[1]


def sync(check=False):
    for name, begin, end, body in [
        ('Collect-SAS94-Metadata.sas', '          /* BEGIN GENERATED PORT PROJECTION */', '          /* END GENERATED PORT PROJECTION */', sas_projection()),
        ('parse_sas94_results.awk', '    # BEGIN GENERATED PORT PROJECTION', '    # END GENERATED PORT PROJECTION', awk_projection()),
    ]:
        p=ROOT/'collectors/sas94'/name
        text=p.read_text();start=text.index(begin);stop=text.index(end,start)+len(end)
        result=text[:start]+begin+'\n'+body+'\n'+end+text[stop:]
        if check:
            if result!=text:raise ValueError('Port projection is out of sync: '+name)
        else:p.write_text(result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true')
    sync(parser.parse_args().check)
