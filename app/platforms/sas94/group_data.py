"""Metadata group inventory, kept separate from the OS-group report section."""
import re

GROUP_PATTERN = r'^oma\.(identitygroup\.[A-Za-z0-9_-]+\.group|group\.[A-Za-z0-9_-]+)\.(display\.name|name|description)$'
GROUP_FIELD = re.compile(GROUP_PATTERN)
COMPONENT_GROUPS = {
    'bihpgrdc': ('bihpgrdc.data.builder.group', 'bihpgrdc.data.admin.group'),
    'bisrvmid': ('vacommon.data.admin.group', 'vacommon.va.users.group', 'vacommon.data.builder.group'),
}


def group_note_allowed(key, cls):
    return bool(GROUP_FIELD.fullmatch(key)) or key in COMPONENT_GROUPS.get(cls, ())


def sas_projection():
    parts=["prxmatch('/"+GROUP_PATTERN+"/',strip(repository_key))>0"]
    parts.extend("(repository_class='"+cls+"' and repository_key in ("+','.join("'"+k+"'" for k in keys)+'))'
                 for cls,keys in COMPONENT_GROUPS.items())
    return "          allowed_report=allowed_report or (query_type='SoftwareComponent' and (\n            "+' or\n            '.join(parts)+'));'


def awk_projection():
    return '\n'.join(['    if (key ~ /'+GROUP_PATTERN+'/) return 1']+
        ['    if (cls=="'+cls+'" && index(" '+' '.join(keys)+' "," " key " ")) return 1'
         for cls,keys in COMPONENT_GROUPS.items()])


def groups(model):
    from .engagement import missing
    from .remaining_data import unique
    rows=[]
    declared_ids={id(r) for r in rows}
    for oid in model.m.ids('IdentityGroup'):
        rows.append({'name':model.m.attr(oid,'Name'),'purpose':model.m.attr(oid,'Desc')})
    seen=set()
    for oid,key in model.m.properties:
        match=GROUP_FIELD.fullmatch(key)
        cls=(model.m.attr(oid,'ClassIdentifier').get('value') or '').casefold()
        if match:
            prefix='oma.'+match[1]
            if (oid,prefix) in seen:continue
            seen.add((oid,prefix))
            display=model.m.prop(oid,prefix+'.display.name')
            name=display if display.get('value') or display.get('status')=='conflict' else model.m.prop(oid,prefix+'.name')
            rows.append({'name':name,'purpose':model.m.prop(oid,prefix+'.description')})
        elif key in COMPONENT_GROUPS.get(cls,()):
            rows.append({'name':model.m.prop(oid,key),'purpose':missing('Group purpose requires a recorded description or owner confirmation.')})
    # Same literal group name from multiple components is one row. A missing
    # description cannot create a second row or erase an available description.
    buckets={};unresolved=[]
    for row in rows:
        name=row['name'].get('value')
        if name:buckets.setdefault(name,[]).append(row)
        else:unresolved.append(row)
    result=[]
    for same in buckets.values():
        names=[r['name'] for r in same]
        manual=[r['purpose'] for r in same if id(r) in declared_ids and r['purpose'].get('value')]
        purposes=manual or [r['purpose'] for r in same
                           if r['purpose'].get('value') or r['purpose'].get('status')=='conflict']
        values=[]
        for record in purposes:
            values.extend(record.get('candidates',[]) if record.get('status')=='conflict' else [record.get('value')])
        purpose=model.m.record(purposes,values,'Explicit group description; absent descriptions require owner input. Membership and names do not prove purpose.')
        if manual and purpose.get('value'):purpose.update(status='provided',method='manual')
        result.append({'name':model.m.record(names,[n['value'] for n in names],'Same literal configured group name; all contributing sources retained.'),'purpose':purpose})
    return unique(result+unresolved)
