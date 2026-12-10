"""Questionnaire contracts and incremental answer merging."""
from dataclasses import dataclass, field
from collections.abc import Mapping, Sequence
from copy import deepcopy


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    group: str
    hint: str = ''
    optional: bool = False
    multiline: bool = False


@dataclass(frozen=True)
class QuestionnaireSchema:
    fields: Sequence[Field]
    labels: Mapping[str, tuple[str, str]]
    choices: Mapping[str, Sequence[str]]
    sheets: Mapping[str, Sequence[str]]
    table_fields: frozenset[str]
    format_id: str
    title: str
    source_only_fields: frozenset[str] = frozenset()
    whole_number_fields: frozenset[str] = frozenset()
    legacy_fields: frozenset[str] = frozenset()
    preserved_response_keys: Mapping[str, str] = field(default_factory=dict)

    @property
    def by_key(self):
        return {item.key: item for item in self.fields}


class WorkbookAnswers(dict):
    """A missing-information workbook supplies additions, never a full snapshot."""
    incremental = False


def merge_answers(existing, incoming, *, table_fields):
    result = deepcopy(existing)
    for key, value in incoming.items():
        value = {'value': value} if isinstance(value, str) else deepcopy(value)
        if not isinstance(value, Mapping):
            raise ValueError('An answer must be text or an answer record.')
        if getattr(incoming, 'incremental', False) and value.get('note') == '':
            value = {k: v for k, v in value.items() if k != 'note'}
        previous = result.get(key, {})
        previous = {'value': previous} if isinstance(previous, str) else previous
        if getattr(incoming, 'incremental', False) and key in table_fields and key in result:
            lines = previous.get('value', '').splitlines()
            lines += [line for line in value.get('value', '').splitlines() if line not in lines]
            result[key] = {**previous, **value, 'value': '\n'.join(lines),
                           'source': '; '.join(dict.fromkeys([previous.get('source', 'Provided by technician'),
                                                             value.get('source', 'Provided by technician (questionnaire additions)')])),
                           'additions': [*previous.get('additions', []), value]}
        else:
            # Missing keys are not a deletion. An explicit empty string clears
            # a value/note, while unrelated imported metadata stays intact.
            result[key] = {**previous, **value}
            if 'value' in value and value['value'] != previous.get('value') and previous:
                history = list(previous.get('response_history', []))
                history.append({k: deepcopy(v) for k, v in previous.items() if k != 'response_history'})
                result[key]['response_history'] = history
                if 'source' not in value:
                    result[key]['source'] = 'Provided by technician'
    return result
