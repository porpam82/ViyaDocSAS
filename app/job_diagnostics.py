"""Private worker diagnostics. Never format exception text, arguments or source lines."""
import builtins
from collections import deque
import errno
import json
from pathlib import Path
import subprocess
import sys
import time

from .config import ROOT

STAGES = {
    'starting': 'worker_start',
    'validation': 'extraction',
    'word': 'report_data_preparation',
    'verification': 'final_verification',
    'evidence': 'evidence_storage',
    'publication': 'publication',
}
WORD_STEPS = {'docx_rendering', 'pagination', 'internal_document_validation', 'publication_preparation'}


class FormattingAuditError(ValueError):
    """Report only controlled OOXML names and ordinal positions, never XML or values."""

    def __init__(self, element, rule, prototype, expected=None):
        from lxml import etree

        def name(node):
            tag = etree.QName(node).localname
            return tag if tag in {
                'tblPr', 'tblGrid', 'trPr', 'tcPr', 'pPr', 'rPr', 'tbl', 'tr', 'tc', 'p', 'r',
                'tcW', 'gridCol', 'vAlign', 'spacing', 'jc', 'keepNext', 'pageBreakBefore',
                'trHeight', 'cantSplit', 'tblHeader', 'color', 'sz', 'highlight', 'rFonts',
            } else 'other'

        kind = name(element)
        super().__init__('Word formatting differs from its source prototypes: ' + kind)
        position = []
        for ancestor in element.iterancestors():
            tag = name(ancestor)
            if tag in {'tbl', 'tr', 'tc', 'p', 'r'}:
                index = 1 + sum(1 for _ in ancestor.itersiblings(ancestor.tag, preceding=True))
                position.append(f'{tag}[{index}]')
        prop = kind
        if expected is not None:
            from itertools import zip_longest
            for actual, source in zip_longest(element, expected):
                if actual is None or source is None or actual.tag != source.tag or actual.attrib != source.attrib:
                    prop += '/' + name(actual if actual is not None else source)
                    break
        self.detail = (f'formatting_mismatch property={prop} element={"/".join(reversed(position)) or "root"} '
                       f'prototype={prototype}/{kind} rule={rule}')


def milliseconds():
    return time.monotonic_ns() // 1_000_000


def exception_fields(error):
    # Only emit names of classes registered in trusted code, never dynamic names.
    cls = type(error)
    module = sys.modules.get(cls.__module__)
    trusted = (module is builtins or cls.__module__.startswith('app.') or
               cls.__module__ in {'sqlite3', 'subprocess', 'zipfile', 'lxml.etree', 'json.decoder', 'tarfile'})
    name = cls.__name__ if trusted and module and vars(module).get(cls.__name__) is cls else 'OtherException'
    detail = 'exception_payload_withheld'
    if isinstance(error, OSError) and type(error.errno) is int:
        detail = errno.errorcode.get(error.errno, 'os_error')
    elif isinstance(error, subprocess.CalledProcessError) and type(error.returncode) is int:
        detail = f'subprocess_exit_{error.returncode}'
    elif isinstance(error, subprocess.TimeoutExpired):
        detail = 'subprocess_timeout'
    elif isinstance(error, MemoryError):
        detail = 'allocation_failed'
    elif isinstance(error, KeyError):
        detail = 'missing_mapping_key'
    elif isinstance(error, TypeError):
        detail = 'invalid_type'
    elif isinstance(error, IndexError):
        detail = 'invalid_index'
    elif isinstance(error, AttributeError):
        detail = 'missing_attribute'
    elif cls is FormattingAuditError:
        detail = error.detail
    elif isinstance(error, ValueError):
        detail = 'invalid_value'
    locations = deque(maxlen=12)
    tb = error.__traceback__
    while tb:
        frame = tb.tb_frame
        path = Path(frame.f_code.co_filename)
        # Exclude customer paths, dynamic code, dependency paths and frame locals.
        module = sys.modules.get(frame.f_globals.get('__name__'))
        if (module and vars(module) is frame.f_globals and str(path) == getattr(module, '__file__', None)
                and path.is_relative_to(ROOT / 'app') and path.suffix == '.py' and '..' not in path.parts):
            locations.append(f'{path.relative_to(ROOT)}:{tb.tb_lineno}')
        tb = tb.tb_next
    return {'exception_class': name, 'exception_detail': detail, 'traceback': ' > '.join(locations)}


def failure_fields(row, reason, *, error=None, exit_status=None):
    progress = json.loads(row['progress'] or '{}')
    stage = row['stage'] if row['stage'] in STAGES else 'starting'
    step = progress.get('substage')
    if stage != 'word' or step not in WORD_STEPS:
        step = STAGES[stage]
    now = milliseconds()
    stage_start = progress.get('stage_ms', now)
    start = progress.get('start_ms', stage_start)
    fields = dict(reason_code=reason, revision=row['revision'], stage=stage, substage=step,
                  elapsed_ms=max(0, now-start), stage_elapsed_ms=max(0, now-stage_start),
                  substage_elapsed_ms=max(0, now-progress.get('step_ms', stage_start)))
    if error is not None:
        fields.update(exception_fields(error))
    if exit_status is not None:
        fields['worker_exit_status'] = exit_status
    return fields
