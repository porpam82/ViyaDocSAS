"""Qualify discovered component evidence without certifying service health."""
from pathlib import PurePosixPath
import re


def retained_configuration(path):
    """Apply the collection exclusions to paths from earlier packages too."""
    parts = PurePosixPath(path.lower()).parts
    if not parts:
        return False
    name = parts[-1]
    if (name.endswith(('.bak', '.backup', '.old', '.orig', '.original', '~'))
            or re.search(r'[._-](?:old(?:[0-9_-].*)?|original|orig|backup|bak|history|historical|'
                         r'\d{8}|\d{4}-\d{2}-\d{2})[.].*(?:cfg|sas|xml|properties|sh|conf)$', name)):
        return True
    for i, part in enumerate(parts[:-1]):
        if part == 'backups' and i and parts[i-1] == 'metadataserver':
            continue  # Native snapshots require the exact runtime check below.
        if part == 'backup' and parts[i+1] == 'vault':
            continue
        if (part in {'original','originals','backup','backups','old','archive','archives',
                     'history','historical','bak','orig'}
                or re.match(r'(?:original|backup|archive|history|old)[._-]', part)
                or (i and parts[i-1] == 'sasenvironmentmanager' and re.match(r'(agent|server)-backup_\d', part))
                or part.endswith(('.bak','.old','.orig','.original'))
                or re.fullmatch(r'lev\d+\.backup', part)
                or part.endswith('.backup') and ('usermods.' in name or name in {'startup.prerequisites','lsf_daemons'})):
            return True
    return False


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
    if not (path and path.startswith(root.rstrip('/') + '/') and not retained_configuration(path) and digest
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
