"""Synchronize account-only SAS/AWK projections. Maintainer tool, not a client dependency."""
from pathlib import Path
import argparse
from app.platforms.sas94.account_rules import sas_projection, awk_projection

ROOT=Path(__file__).resolve().parents[1]


def sync(check=False):
    for name,begin,end,body in (
        ('Collect-SAS94-Metadata.sas','          /* BEGIN GENERATED ACCOUNT PROJECTION */','          /* END GENERATED ACCOUNT PROJECTION */',sas_projection()),
        ('parse_sas94_results.awk','    # BEGIN GENERATED ACCOUNT PROJECTION','    # END GENERATED ACCOUNT PROJECTION',awk_projection()),
    ):
        p=ROOT/'collectors/sas94'/name;text=p.read_text();start=text.index(begin);stop=text.index(end,start)+len(end)
        result=text[:start]+begin+'\n'+body+'\n'+end+text[stop:]
        if check:
            if result!=text:raise ValueError('Account projection out of sync: '+name)
        else:p.write_text(result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true')
    sync(parser.parse_args().check)
