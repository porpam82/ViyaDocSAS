"""Original installation introductions: literal prose, evidenced dynamic slots."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree

from ...documents.text_ranges import text_of, replace_range, highlight_phrases
from ...documents.word import body_child_spans
from .cover import environment_label
from .engagement import EngagementData, missing
from .template import DEFAULT_TEMPLATE, load_contract

FIELDS = {'engagement.installation_execution_summary', 'deployment.distribution_summary'}
MISSING = 'To be confirmed'


def standard_catalog():
    catalog = json.loads((Path(__file__).with_name('assets')/'installation-standard.json').read_text())
    if catalog['source_template_sha256'] != load_contract()['source_template_sha256']:
        raise ValueError('Installation standard text does not match the original template contract.')
    return catalog


class InstallationData:
    def __init__(self, resolver):
        self.resolver = resolver

    def installer(self):
        from .report import ACCEPTED, _source_record
        from .document_history import explicit_record
        r = self.resolver
        if 'sas.installer_account' in r.manual:
            return explicit_record(r, 'sas.installer_account')
        candidates = [f for f in r.facts if f.get('key') == 'sas.installer_account'
                      and f.get('evidence_class') == 'installation_registry']
        valid = [f for f in candidates if f.get('status') in ACCEPTED and f.get('value')]
        values = {f['value'] for f in valid}
        if len(values) > 1 or any(f.get('status') == 'conflict' for f in candidates):
            return missing('Installation-account observations conflict; resolve account scope for each host.', 'conflict')
        if len(values) != 1 or any(not any(r.same_host(f.get('scope', {}).get('host'), h['hostname']) for f in valid) for h in r.hosts):
            return missing('Installation account requires a host-bound registry install_user for each report host, or an attributed installation-account answer. The collecting user is not a substitute.')
        return _source_record(next(iter(values)), valid,
                              derivation='registry.xml /Registry/Key[@name="Machine"]/Key[@name="COMMON"]/Value[@name="install_user"]/@data; recorded installer account, not a live completion check.')

    def resolve(self, key):
        catalog = standard_catalog();spec = catalog['paragraphs'][key]
        engagement = EngagementData(self.resolver)
        records = {}
        for field in dict.fromkeys(re.findall(r'\{\{([^{}]+)\}\}', spec['text'])):
            if field == 'sas.installer_account': record = self.installer()
            elif field == 'sas.release': record = engagement.installed_release()
            elif field == 'sas.revision': record = engagement.media_revision()
            else:
                record = self.resolver.pick('identity.environment')
                if record.get('value'):
                    record = dict(record, value=environment_label(record['value'], suffix=False))
                else:
                    record = dict(record, reason='The environment is missing or conflicting.')
            records[field] = record
        text = re.sub(r'\{\{([^{}]+)\}\}', lambda m:str(records[m[1]].get('value') or MISSING), spec['text'])
        return {'value':text, 'status':'partial' if any(r.get('value') is None for r in records.values()) else 'generated',
                'method':'template_standard','dynamic_fields':records,'fact_ids':list(dict.fromkeys(i for r in records.values() for i in r.get('fact_ids',[]))),
                'sources':[{'type':'template_standard','path':catalog['source_template_name'],
                            'sha256':catalog['source_template_sha256'],'locator':spec['source_locator']},
                           *[s for r in records.values() for s in r.get('sources',[])]],
                'reason':catalog['rule'],
                'limitation':'Static service-report wording designated by the report owner; it does not independently validate installation completion.'}

    def mapping(self):
        fields = [{'field':key,'record':self.resolve(key)} for key in standard_catalog()['paragraphs']]
        return {'schema':'sas94-page-mapping-v1','template_page':10,'section_id':'installation-introductions',
                'language':'en','generated_at':self.resolver.now,'fields':fields,
                'summary':dict(Counter(f['record']['status'] for f in fields)),
                'rule':standard_catalog()['rule'],
                'collector':'Existing registry.xml install_user projection (sas.installer_recorded), environment answer, installed registry release and matching order.xml ship_event. No new collector dependency or question required.',
                'excluded_narrative_fact_ids':[f.get('id') for f in self.resolver.facts if f.get('key') in FIELDS],
                'excluded_narrative_policy':'Previous free-form summaries/diagnostics remain in collection.json; they cannot replace original standard prose.',
                'source_catalog':self.resolver.bundle.get('sources',[])}


def fill_standard_paragraph(paragraph, key, record):
    """Restore original runs and substitute their variable spans only."""
    spec = standard_catalog()['paragraphs'][key]
    original = etree.fromstring(spec['paragraph_xml'].encode())
    for match in reversed(list(re.finditer(r'\{\{([^{}]+)\}\}', text_of(original)))):
        value = str(record['dynamic_fields'][match[1]].get('value') or MISSING)
        replace_range(original, match.start(), match.end(), value.replace('{{','{ {').replace('}}','} }'))
    highlight_phrases(original, MISSING)
    paragraph.clear();paragraph.attrib.update(original.attrib)
    paragraph.extend(deepcopy(list(original)))


def introduction_positions(tree):
    from .report import NS
    nodes = list(tree.find('w:body',NS))
    start = next(i for i,n in enumerate(nodes) if text_of(n) == 'Software Installation Distribution and Details')
    sub = next(i for i in range(start+1,len(nodes)) if text_of(nodes[i]).strip() == 'Installation Distribution')
    if sub != start+2 or text_of(nodes[sub+1]).strip():
        raise ValueError('The original installation introduction layout is not recognised.')
    return {start+1:'engagement.installation_execution_summary',sub+2:'deployment.distribution_summary'}


def revise_installation_introductions(bundle,base_docx,output_docx,*,manual_answers=None):
    from .report import Resolver, NS, _format_audit
    from .evidence import validate_bundle
    if not validate_bundle(bundle)['passed']: raise ValueError('Evidence validation failed.')
    output=Path(output_docx)
    if output.exists(): raise FileExistsError(output)
    contract=load_contract()
    if hashlib.sha256(DEFAULT_TEMPLATE.read_bytes()).hexdigest()!=contract['neutral_template_sha256']:
        raise ValueError('Controlled template changed.')
    with ZipFile(base_docx) as z: parts={n:z.read(n) for n in z.namelist()}
    for n,digest in contract['immutable_parts'].items():
        if hashlib.sha256(parts[n]).hexdigest()!=digest: raise ValueError('Original formatting resource differs: '+n)
    before=parts['word/document.xml'];tree=etree.fromstring(before);body=tree.find('w:body',NS)
    positions=introduction_positions(tree);model=InstallationData(Resolver(bundle,manual_answers));prototypes=[]
    for index,key in positions.items():
        prototypes.append(etree.fromstring(standard_catalog()['paragraphs'][key]['paragraph_xml'].encode()))
        fill_standard_paragraph(body[index],key,model.resolve(key))
    formatting=_format_audit(prototypes,[body[i] for i in positions])
    serialized=etree.tostring(tree,encoding='UTF-8');old_spans=body_child_spans(before);new_spans=body_child_spans(serialized)
    changed=before
    for index in sorted(positions,reverse=True):
        a,b=old_spans[index];c,d=new_spans[index];changed=changed[:a]+serialized[c:d]+changed[b:]
    etree.fromstring(changed);parts['word/document.xml']=changed
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        for n,data in parts.items():z.writestr(n,data)
    return {'document':str(output.resolve()),'page_mapping':model.mapping(), 'validation':{
        'status':'passed','changed_body_indices':list(positions),'only_two_introduction_paragraphs_changed':True,
        'other_zip_members_byte_identical':True,'formatting':formatting,
        'base_document_sha256':hashlib.sha256(Path(base_docx).read_bytes()).hexdigest(),
        'document_sha256':hashlib.sha256(output.read_bytes()).hexdigest()}}


def mapping_markdown(mapping):
    cell=lambda x:str(x).replace('|','\\|').replace('\n','<br>')
    lines=['# Original template page 10 — installation introductions','',mapping['rule'],'']
    for field in mapping['fields']:
        record=field['record'];lines+=['',record['value'],'',
                                     '| Field | Value | Source | Status |','|---|---|---|---|']
        for key,r in record['dynamic_fields'].items():
            sources='; '.join(f"{s.get('path',s.get('type'))}: {s.get('locator','')} (line {s.get('line') or 'not recorded'})" for s in r.get('sources',[]))
            lines.append('| '+' | '.join(map(cell,(key,r.get('value') or MISSING,sources,r['status'])))+' |')
    return '\n'.join(lines+['',mapping['collector'],'',mapping['excluded_narrative_policy'],''])
