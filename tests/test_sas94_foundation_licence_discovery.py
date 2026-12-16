"""Installed SID discovery needs no manually selected additional directory."""
from app.platforms.sas94.cover import CoverData
from app.platforms.sas94.report import Resolver
from tests.test_sas94_cover import licence
from tests.test_sas94_shell_entry import run, package, tools_path


def test_installed_locale_sid_is_collected_without_additional_root(tmp_path):
    home = tmp_path / 'different-home'
    directory = home / 'SASFoundation/9.4/nls/custom-locale'
    directory.mkdir(parents=True)
    sid = directory / 'SAS94_SYNTHETIC.txt'
    names = ['Base SAS', 'SAS Synthetic Licensed Product']
    licence(sid, names)
    before = sid.read_bytes()
    (home / 'install.properties').write_text('sid.site.num=12345678\n')
    tools = tools_path(tmp_path, optional=('sha256sum', 'gzip'))
    result, output = run(tmp_path, '--sas-home', home, '--skip-sas', '--file-content', 'original', tools=tools)
    assert result.returncode == 0, result.stderr
    _, _, bundle = package(output)
    cover = CoverData(Resolver(bundle, {}))
    assert [item['value'] for item in cover.products] == names
    assert all(item['evidence_classes'] == ['supplied_license'] for item in cover.products)
    assert sid.read_bytes() == before
