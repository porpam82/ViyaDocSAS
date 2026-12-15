"""Recognize service control paths; never infer actions, accounts or dependencies."""
import re

from .component_scope import retained_configuration
from .key_configuration import absolute


# Match actual control files, not usermods, installer templates or arbitrary .sh
# files. Instance/context names and configuration levels are intentionally open.
SERVICE_PATHS = (
    (r'/[^/]+/MetadataServer/MetadataServer\.sh$', 'SAS Metadata Server'),
    (r'/ObjectSpawner/ObjectSpawner\.sh$', 'SAS Object Spawner'),
    (r'/[^/]+/OLAPServer/OLAPServer\.sh$', 'SAS OLAP Server'),
    (r'/ConnectSpawner/ConnectSpawner\.sh$', 'SAS/CONNECT Spawner'),
    (r'/Web/Applications/SASWIPSchedulingServices[^/]*/dip/DIPJobRunner\.sh$', 'SAS Web Infrastructure Platform Scheduling Services - DIP Job Runner'),
    (r'/SchedulingServer/SchedulingServer\.sh$', 'Operating System Services Scheduling Server'),
    (r'/[^/]+/WorkspaceServer/WorkspaceServer\.sh$', 'SAS Workspace Server'),
    (r'/[^/]+/PooledWorkspaceServer/PooledWorkspaceServer\.sh$', 'SAS Pooled Workspace Server'),
    (r'/[^/]+/StoredProcessServer/StoredProcessServer\.sh$', 'SAS Stored Process Server'),
    (r'/[^/]+/BatchServer/sasbatch\.sh$', 'SAS DATA Step Batch Server'),
    (r'/Web/Applications/RemoteServices/RemoteServices\.sh$', 'SAS Foundation Services'),
    (r'/Web/WebAppServer/([^/]+)/bin/tcruntime-ctl\.sh$', 'SAS Web Application Server: {1}'),
    (r'/Web/WebServer/bin/httpdctl(?:\.sh)?$', 'SAS Web Server Configuration'),
    (r'/Web/SASEnvironmentManager/agent-[^/]+/bin/hq-agent\.sh$', 'SAS Environment Manager Agent Configuration'),
    (r'/Web/SASEnvironmentManager/server-[^/]+/bin/hq-server\.sh$', 'SAS Environment Manager Configuration'),
    (r'/Web/activemq/bin/activemq(?:\.sh)?$', 'SAS JMS Broker'),
    (r'/Web/geode/instances/([^/]+)/geode-locator\.sh$', 'SAS Cache Locator: {1}'),
    (r'/WebInfrastructurePlatformDataServer/webinfdsvrc\.sh$', 'SAS Web Infrastructure Platform Data Server'),
    (r'/[^/]+/aacmndbsvrc\.sh$', 'SAS Advanced Analytics Common Data Server'),
    (r'/[^/]+/dcmcomdsvrc\.sh$', 'SAS Decision Manager Common Data Server'),
    (r'/SASDeploymentAgent/[^/]+/agent(?:admin)?\.sh$', 'SAS Deployment Agent'),
    (r'/DeploymentTesterServer/DeploymentTesterServer\.sh$', 'SAS Deployment Tester Server'),
    (r'/Applications/SASInformationRetrievalStudioforSAS/IRStudio\.sh$', 'SAS Information Retrieval Studio'),
)


def service_label(path):
    if not absolute(path) or retained_configuration(path):
        return None
    if any(p.casefold() in {'backup', 'backups', 'archive', 'archives', 'old',
                           'scripts', 'src', 'templates', 'temp', 'bundles'}
           for p in path.split('/')):
        return None
    for pattern, label in SERVICE_PATHS:
        match = re.search(pattern, path)
        if match:
            for index, value in enumerate(match.groups(), 1):
                label = label.replace('{'+str(index)+'}', value)
            return label
    return None


def local_control_files(model, host):
    """Yield only host-bound file observations, not conventional path guesses."""
    for row in model.r.inventory.get('configuration_file_references', []):
        if (row.get('status') in model.scope.accepted and row.get('existence_verified')
                and not row.get('directory')
                and model.scope.belongs(row.get('scope', {}).get('host'), host)):
            label = service_label(row.get('path'))
            if label:
                yield row['path'], label, row
    for fact in model.r.facts:
        value = fact.get('value')
        if (fact.get('key') != 'inventory.collection_files' or not isinstance(value, dict)
                or not model.scope.belongs(fact.get('scope', {}).get('host'), host)
                or fact.get('status') not in {'confirmed', 'inferred'}
                or value.get('status') not in {'completed', 'partial'}
                or value.get('lifecycle') in {'reference', 'historical_candidate', 'payload'}
                or not isinstance(value.get('bytes'), int)):
            continue
        label = service_label(value.get('path'))
        if label:
            # Partial CONTENT extraction does not invalidate the observed path.
            yield value['path'], label, {**fact, 'status': 'confirmed'}


# Independent local configuration markers for recognised service controls.
# Session launchers, sample scripts and installed bundles do not qualify.
CONFIGURATION_FILES = {
    'MetadataServer.sh': 'sasv9.cfg', 'ObjectSpawner.sh': 'metadataConfig.xml',
    'OLAPServer.sh': 'sasv9.cfg', 'ConnectSpawner.sh': 'metadataConfig.xml',
    'SchedulingServer.sh': 'sasv9.cfg', 'DeploymentTesterServer.sh': 'Config/DefaultServices.xml',
    'RemoteServices.sh': 'wrapper.conf', 'tcruntime-ctl.sh': 'conf/server.xml',
    'httpdctl': 'conf/httpd.conf', 'hq-agent.sh': 'conf/agent.properties',
    'hq-server.sh': 'conf/hq-server.conf', 'activemq': 'conf/activemq.xml',
    'webinfdsvrc.sh': 'data/postgresql.conf', 'aacmndbsvrc.sh': 'data/postgresql.conf',
    'dcmcomdsvrc.sh': 'data/postgresql.conf',
}


def configured_services(model, host, existing):
    """Same capture, configuration level, instance and independent settings."""
    from pathlib import PurePosixPath
    from .startup_declarations import _Evidence
    from .remaining_data import rec
    from .engagement import missing

    evidence = _Evidence(model, host)
    for path, label, file in local_control_files(model, host):
        if path in existing or file.get('key') != 'inventory.collection_files':
            continue
        capture = evidence.capture(file)
        item = file['value']
        if (not capture or item.get('host') != capture[-1] or item.get('collected_utc') != capture[-2]
                or item['bytes'] <= 0 or str(item.get('rule')).startswith('lifecycle_')):
            continue
        # Older discovery inventories can prove a path without script bytes.
        script = evidence.file(capture, path)
        if not script and (file.get('evidence_class') != 'collection_inventory' or item.get('rule') != 'discovery_inventory' or item.get('sha256')):
            continue
        control = PurePosixPath(path)
        if any(part.casefold() in {'script_templates', 'examples', 'samples'} for part in control.parts):
            continue
        instance = []
        root = control.parent
        name = control.name
        if root.name == 'bin':
            root = root.parent
            name = name.removesuffix('.sh') if name in {'httpdctl.sh','activemq.sh'} else name
        marker = CONFIGURATION_FILES.get(name)
        if name == 'geode-locator.sh':
            # Bind a shared Geode configuration to the exact configured instance.
            base = root.parent.parent
            if not root.name.startswith('ins_'):
                continue
            for directory in model.r.facts:
                match = re.fullmatch(r'configuration[.](cache_locator[.]\d+)[.]directory', directory['key'])
                if not match or directory.get('value') != str(base) or evidence.capture(directory) != capture:
                    continue
                source = directory['source']
                if (directory['status'] not in model.scope.accepted
                        or PurePosixPath(source['path']).name != 'appserver.properties'):
                    continue
                ports = [port for port in model.r.facts_by_key({'configuration.' + match[1] + '.port'})
                         if (port.get('source') or {}).get('source_id') == source['source_id']
                         and port['status'] in model.scope.accepted and evidence.capture(port) == capture]
                if {str(port.get('value')) for port in ports} == {root.name[4:]}:
                    instance = [directory, *ports]
                    root, marker = base, 'config/gemfire.properties'
                    break
        if not marker:
            continue
        config = evidence.file(capture, str(root / marker))
        if not config or not config['value']['bytes']:
            continue
        level = next((p for p in root.parents if any(
            evidence.file(capture, str(p / anchor)) for anchor in ('sas.servers', 'level_env.sh'))), None)
        if not level:
            continue
        kind = rec(label, [file, config, *instance], 'Local service control and instance configuration. Startup unverified.')
        kind.update(membership_basis='configured_instance', runtime_tested=False)
        location = rec(path, file, 'Observed local control path. Executability unverified.')
        location.update(configuration_level=str(level), mapping_basis='configured_instance',
                        declaration_capture=list(capture), observed_script_sha256=item.get('sha256'))
        existing.add(path)
        yield {'type':kind, 'script':location, 'operands':missing('Public operands unverified.'),
               'run_as':missing('Execution account unverified.'), 'depends_on':missing('Dependencies unverified.')}


def _members(model, host):
    """Startup membership, or explicitly authorized provisional review, plus Agent."""
    from pathlib import PurePosixPath
    from .remaining_data import rec, unique
    from .engagement import missing
    from .startup_reference import approval, action_rules, operands

    rows=model.declared_rows('report.startup_services',
        ['type','script','operands','run_as','depends_on'],host)
    # All automatic controller paths use the same captured graph qualifier.
    # Older direct-membership claims cannot bypass newly observed false paths,
    # mutations or unresolved source effects. Legacy inputs remain readable and
    # retain a coverage gap when their missing proof cannot establish membership.
    from .startup_declarations import actual_controller_available, declared_startup_rows
    qualified = declared_startup_rows(model, host)
    controller_available = actual_controller_available(model, host)
    established = {row['script'].get('value') for row in rows}
    rows.extend(row for row in qualified if row['script'].get('value') not in established)
    qualified_paths = {row['script'].get('value') for row in rows}
    if any(row.get('script') not in qualified_paths for row in model.r.rows('startup_services', host)):
        model.issues.append({'section':'services', 'host':host, 'kind':'unproven_legacy_startup_membership',
            'reason':'Legacy direct startup claims require the same captured controller proof as other automatic memberships.'})

    # The report owner may authorize a provisional review while the actual
    # controller is missing. This is a case/host-specific assumption, never the
    # default for future clients or a replacement for an available startup list.
    assumptions=[f for f in model.r.facts
                 if f.get('key')=='report.startup_candidate_review' and f.get('value')=='yes'
                 and f.get('evidence_class') in {'manual_user','operator_assertion'}
                 and f.get('status') in model.scope.accepted
                 and model.scope.belongs(f.get('scope',{}).get('host'),host)]
    approved=approval(model,host)
    rules=action_rules(model,approved)
    provisional=0
    reference_count=0
    if (assumptions or approved) and not rows and not controller_available:
        session_launchers={'SAS Workspace Server','SAS Pooled Workspace Server',
                           'SAS Stored Process Server','SAS DATA Step Batch Server'}
        seen=set()
        for path,label,evidence in local_control_files(model,host):
            if label in session_launchers or label=='SAS Deployment Agent' or path in seen:continue
            seen.add(path)
            if approved:
                reason=('Owner confirmed the common controller structure applies to this host, '
                        'with membership selected from its inventoried service-control files.')
                kind=rec(label,[evidence,*approved],reason)
                kind.update(membership_status='operator_confirmed',mapping_basis='owner_confirmed_reference')
                reference_count+=1
            else:
                reason=('Owner authorized the laboratory example as a provisional startup reference. '
                        'This host has the listed control file, but membership in its sas.servers remains unverified.')
                kind=rec(label,[evidence,*assumptions],reason)
                kind.update(status='inferred',highlight=True,reason=reason,membership_status='assumed')
                provisional+=1
            rows.append({'type':kind,
                'script':rec(path,evidence,'Exact same-host file inventory; startup membership is established separately.'),
                'operands':(operands(path,rules,approved) if approved else None) or missing('No matching child-script operands are available for this control file.'),
                'run_as':missing('Service execution account has not been established.'),
                'depends_on':missing('Startup dependencies have not been established; ordering is not substituted.')})

    # Do not silently turn an absent or partly interpreted controller into a
    # complete service list. Keep a visible gap even if some members are known.
    complete=bool(reference_count or model.declared_rows('report.startup_services',
        ['type','script','operands','run_as','depends_on'],host))
    if not complete:
        reason=('The complete sas.servers startup list has not been established. '
                'Collect the original sas.servers and invoked companion scripts for this host/level. '
                'Metadata launchers and file inventory are not startup membership.')
        if any(row['script'].get('mapping_basis') == 'static_declared_reference' for row in rows):
            reason=('The listed services have qualified configured controller paths. '
                    'Complete coverage of every remaining controller branch and optional source '
                    'has not been established by the captured projection. '
                    'This separate coverage gap does not invalidate the listed service fields.')
        elif controller_available:
            reason=('An actual controller was captured for this host, but its complete configured '
                    'startup membership has not been established. Reference-based inventory '
                    'expansion cannot replace that unresolved controller evidence.')
        if not provisional:
            rows.append({key:missing(reason) for key in ('type','script','operands','run_as','depends_on')})
        model.issues.append({'section':'services','host':host,
                             'kind':'incomplete_startup_coverage','reason':reason})

    if not complete and not provisional:
        rows.extend(configured_services(model,host,{row['script'].get('value') for row in rows}))

    # Explicit owner rule: the separately installed Deployment Agent also belongs
    # here. A registry entry may establish its name, but never invent agent.sh.
    agents=[(path,evidence) for path,label,evidence in local_control_files(model,host)
            if label=='SAS Deployment Agent']
    # agentadmin.sh is the administration entry point. Keep agent.sh evidence
    # in inventory, but do not create a second service for the same installation.
    admin_dirs={str(PurePosixPath(path).parent) for path,_ in agents
                if PurePosixPath(path).name=='agentadmin.sh'}
    agents=[(path,evidence) for path,evidence in agents
            if PurePosixPath(path).name=='agentadmin.sh' or str(PurePosixPath(path).parent) not in admin_dirs]
    products=[r for r in model.r.rows('products',host)
              if r.get('product_id')=='deployagent' and r.get('evidence_class')=='installation_registry'
              and r.get('status') in model.scope.accepted
              and model.scope.belongs(r.get('scope',{}).get('host'),host)]
    if not agents and products:agents=[(None,products)]
    for path,evidence in agents:
        if path and any(r['script'].get('value')==path for r in rows):continue
        rows.append({'type':rec('SAS Deployment Agent',evidence,
                               'Explicit report scope includes Deployment Agent separately from sas.servers.'),
            'script':rec(path,evidence,'Original Deployment Agent control-file path must be collected; registry folder alone is insufficient.'),
            'operands':missing('Collect Deployment Agent control actions; do not copy sas.servers operands.'),
            'run_as':missing('Deployment Agent service account not established.'),
            'depends_on':missing('Deployment Agent dependencies not established.')})

    # An active/enabled, host-scoped Grid service unit is an independent
    # startup controller. Do not promote generic process or launcher listings.
    for unit in model.r.rows('services',host):
        path=unit.get('executable')
        if (unit.get('status') not in model.scope.accepted or unit.get('evidence_class')!='live_system'
                or not model.scope.belongs(unit.get('scope',{}).get('host'),host)
                or not absolute(path) or not unit.get('FragmentPath')
                or not (unit.get('ActiveState')=='active' or unit.get('UnitFileState')=='enabled')
                or any(r['script'].get('value')==path for r in rows)):
            continue
        name=unit.get('Id') or unit.get('name') or ''
        executable=PurePosixPath(path).name
        if executable in {'lsf_daemons','lsf','lsfd'}:
            lsf=True
        elif executable in {'jstartup','js','js_daemons'} and re.search(r'process[-_.]?manager|^js[.]service$',name,re.I):
            lsf=False
        else:
            continue
        from .component_scope import component_reference, identified_component
        components=[c for c in model.r.inventory.get('discovered_components',[])
                    if c.get('type')==('lsf_cluster' if lsf else 'process_manager')
                    and model.scope.belongs(c.get('scope',{}).get('host'),host)
                    and identified_component(c,model.scope.accepted)]
        if not components:continue
        label='LSF' if lsf else 'Process Manager'
        markers = [component_reference(c) for c in components]
        rows.append({'type':rec(label,[unit,*markers],'Local Grid component and service manager unit.'),
                     'script':rec(path,unit,'Exact service unit executable.'),
                     'operands':missing('No verified public operands.'),
                     'run_as':missing('Effective service account unverified.'),
                     'depends_on':missing('Unit dependencies unverified.')})

    from .service_details import enrich
    enrich(model,host,rows)

    # Service-manager fields can enrich an existing member, never add unrelated
    # units or assign the aggregate sas.servers unit to every child service.
    declared_evidence = None
    for result in rows:
        path=result['script'].get('value')
        if not path:continue
        units=[r for r in model.r.rows('services',host)
               if r.get('status') in model.scope.accepted
               and model.scope.belongs(r.get('scope',{}).get('host'),host)
               and path in {r.get('script_location'),r.get('init_script'),r.get('executable')}]
        if units and result['script'].get('mapping_basis') in {'static_declared_reference', 'configured_instance'}:
            from .startup_declarations import _Evidence
            if declared_evidence is None:
                declared_evidence = _Evidence(model, host)
            script = result['script']
            capture = tuple(script.get('declaration_capture') or ())
            if not declared_evidence.file(capture, path, script.get('observed_script_sha256')):
                units = []
            else:
                units = [unit for unit in units if declared_evidence.capture(unit) == capture]
        if units:
            result['script']['service_units']=sorted({u['Id'] for u in units if u.get('Id')})
        for key in ('run_as','depends_on'):
            candidates=[]
            for unit in units:
                value=(unit.get('run_as') or unit.get('User')) if key=='run_as' else (
                    '\n'.join(k+': '+unit[k] for k in ('Requires','Wants','After') if unit.get(k)) or unit.get('depends_on'))
                if value:candidates.append((value,unit))
            if len({v for v,_ in candidates})==1:
                if key == 'run_as' and result[key].get('mapping_basis') == 'observed_effective_process_identity':
                    # systemd User identifies the script's execution account;
                    # the observed child may legitimately switch identity.
                    result[key]['service_manager_account'] = rec(candidates[0][0], [r for _, r in candidates],
                        'Configured account executing the exact service entry point; may differ from the effective child account.')
                    continue
                if result[key].get('status') in {'conflict','provided'}:
                    continue
                result[key]=rec(candidates[0][0],[r for _,r in candidates],
                                'Exact same-host executable match; systemd requirement/wish/order labels retained.')
                if key=='depends_on':
                    result[key]['after_units']=sorted({name for _,unit in candidates for name in (unit.get('After') or '').split()})
            elif candidates:
                if result[key].get('status')=='provided' or result[key].get('mapping_basis')=='observed_effective_process_identity':
                    continue
                result[key]=dict(missing('Conflicting unit observations.', 'conflict'),
                                 candidates=[rec(v,u) for v,u in candidates],highlight=True)
                model.issues.append({'section':'services','host':host,'kind':'conflicting_unit_observations','field':key})
    from .service_order import exclude
    return exclude(model, host, unique(rows))


def startup_rows(model, host):
    # Resolve each machine once before joining cross-machine prerequisites.
    from .service_order import order
    from .service_dependencies import apply_documented_dependencies
    if not hasattr(model, '_service_members'):
        model._service_members = {}
        for machine in model.r.hosts:
            owner = machine.get('hostname') or machine.get('fqdn')
            if owner and owner not in model._service_members:
                model._service_members[owner] = _members(model, owner)
    members = model._service_members
    if host not in members:
        members[host] = _members(model, host)
    rows = members[host]
    levels = {}
    for row in rows:
        levels.setdefault(row['script'].get('configuration_level'), []).append(row)
    for group in levels.values():
        apply_documented_dependencies(model, host, group)
    return order(model, host, rows)
