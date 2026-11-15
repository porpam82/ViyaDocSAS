"""Information origin is independent of processing, review status or formatting."""
from dataclasses import dataclass

SOURCE = 'source_supported'
TEMPLATE = 'template_content'
TECHNICIAN = 'technician_provided'
CREATED = 'ai_created'
VALIDATION = 'ai_validation_note'
ORIGINS = {
    SOURCE: 'SOURCE-SUPPORTED / EXTRACTED',
    TEMPLATE: 'TEMPLATE CONTENT',
    TECHNICIAN: 'TECHNICIAN-PROVIDED',
    CREATED: 'AI-INFERRED / AI-CREATED',
    VALIDATION: 'AI-GENERATED VALIDATION NOTE',
}
GENERATED = {CREATED, VALIDATION}
AI = '[AI-GENERATED — NEEDS REVIEW]'


def origin(value, default=SOURCE):
    # Read previously saved facts without treating review status as authorship.
    value = value or default
    if value == 'ai_generated':
        value = VALIDATION if default == VALIDATION else CREATED
    if value not in ORIGINS:
        raise ValueError('Unknown content provenance category: ' + str(value))
    return value


@dataclass(frozen=True)
class Content:
    text: str
    origin: str
    reference: str

    def __post_init__(self):
        if self.origin not in ORIGINS or not self.reference:
            raise ValueError('Every populated fragment needs an origin and a reference.')

    @property
    def rendered(self):
        if self.origin not in GENERATED or not self.text:
            return self.text
        return ('\n' if self.text.startswith('\n') else '') + AI + '\n' + self.text.lstrip('\n')
