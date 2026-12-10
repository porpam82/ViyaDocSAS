"""Presentation names must not alter native answer scopes or provenance."""
from copy import deepcopy
from app.web.field_labels import sas94_field_label, sas94_group_label
from app.platforms.sas94.template import load_contract, normalize_field, section_for


def test_native_catalogue_gets_readable_labels_and_groups():
    for key in load_contract()['fields']:
        row = {'field':key, 'normalized_field':normalize_field(key)}
        label = sas94_field_label(row)
        assert label and not any(marker in label for marker in ('[]', 'item.', '_', '@row:'))
        group = sas94_group_label(section_for(key))
        assert group and '<servidor>' not in group
    assert sas94_field_label({'field':'document.version'}) == 'Versão'
    assert sas94_field_label({'field':'engagement.customer_contacts[].role'}) == 'Participante do cliente — Função'
    assert sas94_group_label('4.<servidor>.6 Location of SAS log files') == 'Localização dos logs'


def test_labels_preserve_host_evidence_and_never_mutate_stable_keys():
    row={'field':'servers[grid01].ports.item.port_number','answer_key':'servers[grid01].ports.item.port_number@row:internal1234',
         'host':'grid01','sources':[{'id':'source-1','sha256':'abc'}]}
    before=deepcopy(row)
    hosts=[{'hostname':'grid01','fqdn':'grid01.synthetic.example.test'}]
    assert sas94_field_label(row,hosts,row_number=2)=='Porta · grid01.synthetic.example.test · Linha 2'
    assert row == before
    assert sas94_field_label(row,[]) == 'Porta · grid01'
    assert 'internal1234' not in sas94_field_label(row,hosts)


def test_human_label_preserved_and_unfamiliar_key_has_safe_fallback():
    assert sas94_field_label({'field':'example.native_id','label':'Descrição aprovada'})=='Descrição aprovada'
    assert sas94_field_label({'field':'future_extension.new_value'})=='New value'
