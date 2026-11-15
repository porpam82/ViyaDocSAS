"""Positions, anchors and intentional examples in the supported Viya template."""
import re

from ...documents.word import text_of

COVER_FIELDS = [(8, 9, 'document.solution_name', '[ Insert SAS Solution name ]'),
                (12, 13, 'customer.name', '[INSERT CUSTOMER NAME OR LOGO]')]

EMPTY_INCIDENT_TEXT = 'No incidents were reported.'

EMPTY_INCIDENT_REFERENCE = 'User-supplied wording and rule for empty sections 2.3.1–2.3.4'

COMMAND_EXAMPLE_PARAMETERS = re.compile(r'<(?:pod-name|name-of-pod|app-name|backup-job-name)>')


def template_tail_start(elements):
    """Both supplied v2 revisions share the same final twenty body elements.

    The latest revision adds four paragraphs in section 4. Earlier field and
    command anchors remain unchanged; section 5 and the support tail shift.
    """
    if len(elements) not in {277, 281}:
        raise ValueError('O modelo Word mudou. É necessário rever a correspondência dos campos antes de gerar.')
    start = len(elements) - 20
    expected = {0: 'Important Files', 1: 'Deployment Report', 6: 'Additional Support'}
    if (any(text_of(elements[start + offset]).strip() != text for offset, text in expected.items())
            or '[INSERT' not in text_of(elements[start + 3])):
        raise ValueError('O modelo Word mudou. É necessário rever a correspondência dos campos antes de gerar.')
    return start
