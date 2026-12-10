"""Shared evidence rules for deployment topology and observed Linux machines."""
import re

DEPLOYMENT_TYPES = {'Single Machine Deployment', 'Multi-Machine Deployment'}


class DeploymentData:
    def __init__(self, resolver):
        from .report import ACCEPTED, _source_record
        from .cover import missing
        self.resolver = resolver
        self.accepted, self.record, self.missing = ACCEPTED, _source_record, missing

    def deployment_evidence(self):
        """Positive evidence can prove multiple machines; one sample is not exhaustive.

        Count only observed Linux identities with host-bound SAS evidence. Merge
        explicitly associated aliases; never count VIPs, Metadata endpoints or
        planned client workstations as additional observed SAS machines.
        """
        r = self.resolver
        observed = [f for f in r.facts if f.get('key') in {'system.hostname', 'system.fqdn'}
                    and f.get('status') in self.accepted and f.get('value')
                    and f.get('evidence_class') in {'live_system', 'supplied_linux_capture'}
                    and f.get('scope', {}).get('host')]
        groups = []
        for fact in observed:
            names = {str(fact['value']).casefold().rstrip('.'), fact['scope']['host'].casefold().rstrip('.')}
            members = [fact]
            # Resolve transitive aliases too, independent of source order.
            while any(group[0] & names for group in groups):
                group = next(group for group in groups if group[0] & names)
                names |= group[0]; members += group[1]; groups.remove(group)
            groups.append((names, members))
        machines, evidence = [], []
        for names, members in groups:
            sas = [f for f in r.facts if str(f.get('scope', {}).get('host') or '').casefold().rstrip('.') in names
                   and f.get('status') in self.accepted and f.get('value')
                   and f.get('evidence_class') not in {'planned', 'planned_configuration', 'supplied_license', 'manual_user', 'operator_assertion'}
                   and (str(f.get('key', '')).startswith('sas.paths.')
                        or f.get('key') in {'sas.version', 'sas.release', 'inventory.products', 'inventory.configuration', 'inventory.components'})]
            if sas:
                machines.append(sorted(names)); evidence.extend(members + sas[:1])
        planned = [row for row in r.rows('planned_machines') if row.get('status') in self.accepted
                   and re.search(r'server|middle tier|grid|lasr', ' '.join(row.get('purposes', [])), re.I)]
        suggestion = ('Multi-Machine Deployment' if len(machines) >= 2 else
                      'Single Machine Deployment' if len(machines) == 1 else None)
        basis = 'Observed Linux machines with host-bound SAS evidence'
        if suggestion is None and planned:
            suggestion = 'Single Machine Deployment' if len(planned) == 1 else 'Multi-Machine Deployment'
            basis = 'Deployment plan server machines; planned client-only workstations excluded; not installed topology proof'
        confirmed = len(machines) >= 2 and bool(r.pick('identity.environment').get('value'))
        return {'suggestion': suggestion, 'status': 'confirmed' if confirmed else 'inferred' if suggestion else 'not_found',
                'observed_sas_machines': machines, 'basis': basis,
                'record': self.record('Multi-Machine Deployment', evidence,
                    derivation='At least two distinct observed Linux machines have host-bound SAS evidence in the same environment. '
                               'A full inventory is not required to prove multiplicity.') if confirmed else None,
                'sources': [row['source'] for row in (evidence or planned) if row.get('source')],
                'limitation': 'One observed machine or one planned server cannot prove the absence of additional SAS machines. '
                              'Metadata names/endpoints can be aliases or remote/client objects, so they are not physical machine counts.'}

    def resolve(self, field):
        observed = self._resolve(field)
        if field != 'deployment.topology' or field not in self.resolver.manual:
            return observed
        answer = self.resolver.manual[field]
        supplied = answer if isinstance(answer, dict) else {'value': answer}
        value = supplied.get('value')
        if supplied.get('decision') in {'observed', 'unresolved'} or not value:
            return self.resolver.manual_record(field, observed)
        if value not in DEPLOYMENT_TYPES:
            return dict(self.missing('Use Single Machine Deployment or Multi-Machine Deployment; roles and tiers are recorded separately.'),
                        status='conflict', highlight=True, resolution={'type':'unsupported_topology','manual':supplied,'previous':observed})
        automatic = self.deployment_evidence()
        if value == 'Single Machine Deployment' and len(automatic['observed_sas_machines']) > 1:
            return dict(self.missing('A single-machine declaration conflicts with multiple independently observed SAS machines.'),
                        status='conflict', highlight=True, resolution={'type':'topology_contradiction','manual':supplied,'previous':observed},
                        automatic_evidence=automatic)
        return self.resolver.manual_record(field, observed)

    def _resolve(self, field):
        r = self.resolver
        if field == 'deployment.topology':
            automatic = self.deployment_evidence()
            candidates = [f for f in r.facts if f.get('key') in {'deployment.type', 'deployment.deployment_type'}]
            accepted = [f for f in candidates if f.get('status') in self.accepted and f.get('value')]
            values = {str(f['value']) for f in accepted}
            if automatic['record'] and 'Single Machine Deployment' in values:
                return dict(self.missing('The operator declared a single machine but at least two observed SAS machines are evidenced.'),
                            status='conflict', automatic_evidence=automatic)
            if any(f.get('status') == 'conflict' for f in candidates) or len(values) > 1:
                return dict(self.missing('Conflicting environment deployment declarations; operator confirmation is required.'),
                            status='conflict', candidates=[{'value': f.get('value'), 'source': f.get('source')} for f in candidates])
            if not values or not values <= DEPLOYMENT_TYPES:
                if not values and automatic['record']:
                    return automatic['record']
                return dict(self.missing('Automatic evidence is insufficient to confirm the complete deployment. '
                                        'Review the suggestion and confirm the environment only if needed.'), automatic_evidence=automatic)
            return self.record(next(iter(values)), accepted)
        if field == 'deployment.operating_systems':
            facts = [f for f in r.facts if f.get('key') == 'system.os'
                     and f.get('status') in self.accepted and f.get('value')]
            if not facts:
                return self.missing('Linux distribution/version not supplied; a SAS platform code is not a substitute.')
            names = list(dict.fromkeys(str(f['value']) for f in facts))
            displayed = []
            for name in names:
                redhat = re.fullmatch(r'(Red Hat Enterprise Linux) release ([0-9.]+)(?: \([^)]+\))?', name)
                displayed.append(' '.join(redhat.groups()) if redhat else name)
            return dict(self.record(' / '.join(displayed), facts,
                derivation='Linux source name and version; omit only release and the RHEL codename, retaining the captured text.'),
                raw_value=names)
        return None
