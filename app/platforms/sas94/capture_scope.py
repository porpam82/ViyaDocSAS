"""Shared join boundaries for original collection captures, including legacy JSON.

A caller-provided collection ID or repeated Metadata URI is not a capture
identity. This module only compares recorded provenance; it opens no files.
"""
from pathlib import PurePosixPath
import re


def capture_identity(row, source_catalog):
    """Identify an original package, or an explicitly bounded original-file set."""
    reference = row.get('source') or {}
    source = source_catalog.get(reference.get('source_id')) or {}
    package = source.get('package') or {}
    if package:
        if (package.get('path') and isinstance(package.get('sha256'), str)
                and re.fullmatch(r'[0-9a-f]{64}', package['sha256'])):
            return ('package', package['path'], package['sha256'])
        # Incomplete recorded package metadata must not downgrade to a shared
        # directory/collection-ID boundary.
        return ('source', reference.get('source_id'), reference.get('path'), reference.get('sha256'))
    path, relative = source.get('path'), source.get('relative_path')
    if isinstance(path, str) and isinstance(relative, str):
        absolute, member = PurePosixPath(path), PurePosixPath(relative)
        if (absolute.is_absolute() and not member.is_absolute() and member.parts
                and '..' not in member.parts and absolute.parts[-len(member.parts):] == member.parts):
            return ('original_files', str(absolute.parents[len(member.parts) - 1]))
    # A missing source catalog cannot establish that distinct captured files
    # belong to one execution, even when their user-declared groups match.
    return ('source', reference.get('source_id'), reference.get('path'), reference.get('sha256'))


def query_capture_scope(row, source_catalog):
    """Package/root, original query directory, query host and capture time.

    Per-row SAS query timestamps legitimately change while one query runs and
    are retained as provenance, not used to split related query results.
    """
    reference = row.get('source') or {}
    source = source_catalog.get(reference.get('source_id')) or {}
    return (capture_identity(row, source_catalog),
            row.get('scope', {}).get('source_group'), row.get('host'),
            reference.get('collected_at') or source.get('collected_at'))


def same_capture(first, second, source_catalog):
    """Allow cross-directory configuration joins only within one capture."""
    left, right = capture_identity(first, source_catalog), capture_identity(second, source_catalog)
    if left != right:
        return False
    if left[0] == 'package':
        return True
    # Legacy original-file analyses have no package. Their known timestamps
    # and explicit groups still constrain which source files can corroborate.
    a, b = query_capture_scope(first, source_catalog), query_capture_scope(second, source_catalog)
    return a[1] == b[1] and a[3] == b[3]
