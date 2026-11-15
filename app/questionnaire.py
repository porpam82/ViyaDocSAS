"""Questionnaire contracts and incremental answer merging."""
from dataclasses import dataclass, field
from collections.abc import Mapping, Sequence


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
    result = dict(existing)
    for key, value in incoming.items():
        if getattr(incoming, 'incremental', False) and key in table_fields and key in result:
            previous = result[key]
            previous = {'value': previous} if isinstance(previous, str) else previous
            lines = previous.get('value', '').splitlines()
            lines += [line for line in value.get('value', '').splitlines() if line not in lines]
            result[key] = {**previous, 'value': '\n'.join(lines),
                           'source': '; '.join(dict.fromkeys([previous.get('source', 'Provided by technician'),
                                                             value.get('source', 'Provided by technician (questionnaire additions)')])),
                           'additions': [*previous.get('additions', []), value]}
        else:
            result[key] = value
    return result
