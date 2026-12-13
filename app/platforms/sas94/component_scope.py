"""Qualify discovered component evidence without certifying service health."""
from pathlib import PurePosixPath
import re


def metadata_snapshot_root(path):
    """Return the native Collector's exact timestamp boundary, if evidenced."""
    timestamp = r'\d{4}-\d{2}-\d{2}T\d{2}_\d{2}_\d{2}'
    match = (re.search(r'^(.*?/MetadataServer/Backups/' + timestamp + r'(?:[+-]\d{2}_\d{2})?)(?:/|$)', path, re.I)
             or re.search(r'^(.*?/Backup/Vault/' + timestamp + r')/metadataserver(?:/|$)', path, re.I))
    return match[1] if match else None


def metadata_snapshot(path):
    """Recognized retained Metadata layout, not a generic 'backup' exclusion."""
    return metadata_snapshot_root(path) is not None


def simulation_workspace_template_root(path):
    """Recognize the installed Simulation Studio workspace template layout.

    These launcher templates contain installation-substitution tokens; their
    marker filenames and generic runtime catalogue labels do not prove that
    a Workspace instance was configured here. Keep the inventory, allowing an
    attributable current process inside this exact boundary to qualify use.
    Ordinary directories containing 'template' or 'backup' are unaffected.
    """
    match = re.search(r'^(.*?/SASSimulationStudio/[^/]+/template_(?:unx|usermods)/workspaceserver)(?:/|$)', path)
    return match[1] if match else None


def runtime_binding(row, *, within=None):
    root = within or (row.get('paths') or {}).get('root')
    if not root:
        return False
    return any(link.get('status') in {'completed', 'confirmed', 'observed'}
               and link.get('association') == 'longest_path_prefix'
               and (link.get('matched_path') == root
                    or str(link.get('matched_path') or '').startswith(root.rstrip('/') + '/'))
               and (link.get('source') or {}).get('command')
               and re.fullmatch(r'[0-9a-f]{64}', (link.get('source') or {}).get('sha256') or '')
               for link in row.get('processes', []))


def component_reference(row):
    """Cite the registered fact. Nested 'sources' are raw discovery observations."""
    return {key: row[key] for key in ('source', 'fact_id', 'status', 'evidence_class') if key in row}


def identified_component(row, accepted):
    """Return placement state for a local, source-qualified component only.

    Collection completeness is independent from positive marker evidence. A
    filename marker establishes configuration presence, never a running service.
    The source must also be a selected runtime-lifecycle file in the component.
    """
    root = (row.get('paths') or {}).get('root')
    if (row.get('status') not in accepted or row.get('evidence_class') != 'component_discovery'
            or row.get('locality') != 'local'
            or row.get('identification_status') not in {'identified', 'confirmed'}
            or not isinstance(root, str) or not root.startswith('/') or '..' in PurePosixPath(root).parts):
        return None
    runtime = runtime_binding(row)
    if (metadata_snapshot(root) or simulation_workspace_template_root(root)) and not runtime:
        return None
    source = row.get('source') or {}
    path = source.get('path') or source.get('file')
    digest = source.get('sha256')
    # The classifier can legitimately label a command-identified component
    # filesystem when it also found auxiliary files. The attributed current
    # process still proves placement; that summary kind cannot revoke it.
    if runtime:
        return 'observed'
    if not (path and path.startswith(root.rstrip('/') + '/') and digest
            and re.fullmatch(r'[0-9a-f]{64}', digest)):
        return None
    if any(item.get('path') == path and item.get('lifecycle') == 'runtime'
           and item.get('kind') == 'file' and item.get('sha256') == digest
           for item in row.get('files', [])):
        return 'observed' if runtime else 'configured'
    return None


def current_component_source(row, path, accepted):
    """An explicit current process reference takes precedence over a timestamp."""
    root = (row.get('paths') or {}).get('root') or ''
    boundary = metadata_snapshot_root(path) or simulation_workspace_template_root(path)
    return (bool(root) and path.startswith(root.rstrip('/') + '/')
            and bool(identified_component(row, accepted))
            and (not boundary or runtime_binding(row, within=boundary)))
