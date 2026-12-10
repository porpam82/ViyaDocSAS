"""Independent regression for specialized Software Order decision policy."""
from copy import deepcopy
import json

import pytest

from app.platforms.sas94.evidence import analyze_sources, consolidate, validate_bundle
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.software_order import SoftwareOrderData
from .test_sas94_order_email import input_mail
from .test_sas94_software_order import SID, bundle


@pytest.mark.parametrize('decision,status,value,superseded', [
    (None, 'not_found', None, True),
    ('observed', 'not_found', None, False),
    ('manual', 'provided', '20GB', False),
    ('unresolved', 'conflict', None, False),
])
def test_partial_commercial_order_coverage_preserves_gap_and_explicit_decision(
        tmp_path, decision, status, value, superseded):
    inputs = tmp_path / 'inputs'
    bundle(inputs)
    (inputs / 'SAS94_second.txt').write_text(
        SID.replace('TEST01', 'TEST02').replace('12345678', '87654321'))
    data = consolidate([
        analyze_sources(inputs, client='Example Customer', environment='TEST'),
        input_mail(tmp_path),
    ])
    assert validate_bundle(data)['passed']
    key = 'software_order.depot_space_required'
    observed = SoftwareOrderData(Resolver(data, {})).resolve(key)
    assert observed['status'] == 'not_found'
    assert 'every licensed order' in observed['reason']
    answer = {'value': '20GB', 'provisional': True,
              'provided_by': 'independent reviewer', 'note': 'Unverified estimate.'}
    if decision is not None:
        answer['decision'] = decision
    answers = {key: answer}
    original = deepcopy(answers)
    records = [SoftwareOrderData(Resolver(data, answers)).resolve(key),
               Resolver(data, answers).resolve(key, {})]
    for record in records:
        assert record['status'] == status and record['value'] == value
        assert bool(record.get('provisional_answer_superseded')) == superseded
        assert bool(record.get('highlight')) is (decision in {'manual', 'unresolved'})
        resolution = record['resolution']
        if decision == 'manual':
            assert resolution['previous']['status'] == 'not_found'
            assert 'every licensed order' in resolution['previous']['reason']
            assert record['validation_status'] == 'pending_visual_review'
        else:
            assert (resolution.get('rejected_manual') or resolution.get('manual')) == answer
    assert answers == original


@pytest.mark.parametrize('key', [
    'software_order.site_number', 'software_order.contracts_site_number',
    'software_order.order_date',
])
def test_generic_and_specialized_paths_still_reject_commercial_placeholders(tmp_path, key):
    data = bundle(tmp_path)
    answers = {key: {'value': '00', 'decision': 'manual', 'provided_by': 'reviewer'}}
    for record in (SoftwareOrderData(Resolver(data, answers)).resolve(key),
                   Resolver(data, answers).resolve(key, {})):
        assert record['status'] == 'not_found' and record['value'] is None
        assert 'placeholder' in record['reason']


@pytest.mark.parametrize('decision', ['observed', 'manual', 'unresolved'])
def test_review_decision_cannot_unwithhold_installation_key(tmp_path, decision):
    data = bundle(tmp_path)
    key = 'software_order.installation_key'
    answers = {key: {'value': 'SYNTHETIC_CONFIDENTIAL_INSTALLATION_KEY', 'decision': decision}}
    for record in (SoftwareOrderData(Resolver(data, answers)).resolve(key),
                   Resolver(data, answers).resolve(key, {})):
        assert record['status'] == 'withheld'
        assert 'SYNTHETIC_CONFIDENTIAL_INSTALLATION_KEY' not in json.dumps(record)
