"""Computed coverage must not hide the review's source-controlled identity."""
from app.platform_service import field_groups, fields_and_records
from tests.test_sas94_service_coverage_document import delivered
from tests.test_sas94_service_quality import service_model


def test_readonly_identity_and_its_notes_remain_visible_with_computed_coverage(delivered):
    _, result = delivered
    bundle = {**service_model().r.bundle, '_web_coverage': result['coverage']}
    job = {'platform': 'sas94', 'extracted': bundle, 'answers': {}}
    fields, records = fields_and_records(job)
    identity = next(key for key in records if key.endswith('.summary.machine_name'))
    assert records[identity]['editable'] is False
    assert identity in {field.key for field in fields}
    assert not any(key.endswith('.services.inventory_coverage') for key in records)

    note = 'Confirm the source-backed identity during customer review.'
    job['answers'][identity] = {'note': note}
    groups, after, _ = field_groups(job)
    item = next(item for group in groups.values() for item in group
                if item['field']['key'] == identity)
    assert item['field']['readonly'] is True
    assert item['answer'] == {'note': note}
    assert after[identity]['value'] == records[identity]['value']
