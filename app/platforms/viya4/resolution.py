"""Resolve Viya source fields and technician answers using existing field rules."""
from .fields import FIELDS
from ...redaction import redact
from ...provenance import SOURCE, TECHNICIAN, VALIDATION, GENERATED, origin


def resolve(extracted, answers, *, fields=FIELDS):
    from .fields import CHOICES
    result = {}
    translations = {'sim': 'Yes', 'não': 'No', 'nao': 'No', 'dedicado': 'Dedicated', 'partilhado': 'Shared', 'non-dedicated': 'Shared'}
    unknown = {'não sei', 'nao sei', "i don't know", 'unknown', 'desconhecido'}
    for field in fields:
        observed = (extracted or {}).get('facts', {}).get(field.key)
        if observed:
            observed = {**observed, 'content_origin': origin(observed.get('content_origin'))}
        supplied = answers.get(field.key, {})
        if isinstance(supplied, str):
            supplied = {'value': supplied}
        raw = redact(supplied.get('value', '')).strip()
        historical = redact(supplied.get('original_response', raw))
        equivalent = translations.get(historical.strip().casefold(), historical).casefold() == raw.casefold()
        original = historical if equivalent else raw
        note = redact(supplied.get('note', '')).strip()
        value = translations.get(raw.casefold(), raw) if field.key in CHOICES else raw
        is_unknown = raw.casefold() in unknown
        context_note = (extracted or {}).get('questionnaire_context_note', '') if (value or note) else ''
        source = supplied.get('source', 'Provided by technician')
        if (extracted or {}).get('questionnaire_customer'):
            source += ' — ' + extracted['questionnaire_customer']
        manual = {'value': value, 'source': source, 'status': 'provided', 'note': note, 'content_origin': TECHNICIAN,
                  'technician_response': original}
        # Review status describes reliability, not authorship. Keep source text
        # separate from generated assessments for Word/Excel presentation.
        supplied_notes = ([{'text': 'Technician note: ' + note, 'origin': TECHNICIAN, 'source': source}]
                          if note else [])
        manual['note_parts'] = list(supplied_notes)
        if is_unknown:
            manual['status'] = 'review'
            manual['note'] = 'The technician response does not supply the requested information. ' + note
            manual['note_parts'].insert(0, {'text': 'The technician response does not supply the requested information.', 'origin': VALIDATION})
        elif field.key == 'deployment.application_exposure' and value.casefold() in {'yes', 'no'}:
            manual['status'] = 'review'
            manual['note'] = 'The response does not resolve this controlled-choice question. ' + note
            manual['note_parts'].insert(0, {'text': 'The response does not resolve this controlled-choice question.', 'origin': VALIDATION})
        observed_notes = []
        if observed:
            observed_notes = [{**part, 'origin': origin(part.get('origin'), VALIDATION)}
                              for part in observed.get('note_parts', [])]
            if 'note_parts' not in observed and observed.get('note'):
                observed_notes = [{'text': observed['note'], 'origin': VALIDATION}]
        decision = supplied.get('decision')
        reason = redact(supplied.get('decision_reason', '')).strip()
        if observed and decision == 'manual' and value and not is_unknown:
            result[field.key] = {**manual, 'collected_reference': observed,
                                 'decision': 'manual', 'decision_reason': reason}
        elif observed and decision == 'observed':
            result[field.key] = {**observed, 'questionnaire_reference': manual,
                                 'decision': 'observed', 'decision_reason': reason,
                                 'note_parts': [*observed_notes, *supplied_notes]}
        elif field.key == 'customer.name' and value and not is_unknown:
            # The engagement's customer identity is explicitly owned by the
            # questionnaire, even when the licence holder has another name.
            result[field.key] = manual
            if observed:
                result[field.key]['collected_reference'] = observed
        elif field.key == 'deployment.directory' and observed and observed['value'] and observed['content_origin'] == SOURCE:
            legacy_note = 'Path used by the collector; confirm this was the installation deployment directory.'
            directory_notes = [p for p in observed_notes if p['text'] != legacy_note]
            result[field.key] = {**observed, 'technician_response': original,
                                 'note_parts': [*directory_notes, *supplied_notes],
                                 'questionnaire_reference': manual}
            if observed.get('note') == legacy_note:
                result[field.key].update(status='observed', note='', previous_validation_note=legacy_note)
        elif field.key in {'engagement.customer_personnel', 'engagement.sas_personnel'}:
            result[field.key] = manual
            if not value and not note:
                result[field.key]['status'] = 'optional'
        elif observed and observed['content_origin'] in GENERATED and value and not is_unknown:
            # An explicit answer is evidence, even when it agrees with an earlier
            # inference. Do not publish that inference as an equivalent source.
            result[field.key] = manual
        elif observed and value and not is_unknown and value.casefold() != str(observed['value']).strip().casefold():
            result[field.key] = {'value': '', 'source': '', 'status': 'review',
                                 'note': 'Conflicting source values; no value was selected. ' + note,
                                 'note_parts': [{'text': 'Conflicting source values; no value was selected.', 'origin': VALIDATION},
                                                *observed_notes, *supplied_notes],
                                 'technician_response': original,
                                 'alternatives': [{'value': observed['value'], 'source': observed['source'],
                                                   'content_origin': observed['content_origin']},
                                                  {'value': value, 'source': source, 'content_origin': TECHNICIAN}]}
        elif observed:
            result[field.key] = {**observed, 'technician_response': original,
                                 'note_parts': [*observed_notes,
                                                *([{'text': 'Technician response: ' + original, 'origin': TECHNICIAN, 'source': source}] if original else []),
                                                *supplied_notes],
                                 'note': observed.get('note', '') + (f' Technician response: {original}.' if original else '') +
                                 (' Technician note: ' + note if note else '')}
        elif value or note:
            result[field.key] = manual
        else:
            result[field.key] = {'value': '', 'source': '', 'status': 'optional' if field.optional else 'missing',
                                 'note_parts': [{'text': 'Information was not found in the supplied sources.', 'origin': VALIDATION}],
                                 'note': 'Information was not found in the supplied sources.'}
        result[field.key].setdefault('content_origin', SOURCE)
        if context_note:
            # A known difference between source contexts belongs in the audit.
            # It does not make every supplied response uncertain or generated.
            # Field-specific conflicts/unknown answers retain their own status.
            result[field.key]['context_note'] = context_note
    return result
