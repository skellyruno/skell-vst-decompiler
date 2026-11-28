"""Read-only input identity and serialized-preset schema census. No vendor execution or values exported."""
import argparse, collections, hashlib, io, json, re, zipfile
from pathlib import Path, PurePosixPath
import xml.etree.ElementTree as ET
from vmr_archive_audit import Segments, fingerprint, pe_metadata

def digest(b): return hashlib.sha256(b).hexdigest()
def bounded_xml(b):
    if isinstance(b,str): b=b.encode('utf-8')
    if not 0<len(b)<=2*1024*1024 or b'\0' in b or re.search(rb'<!\s*(?:DOCTYPE|ENTITY)',b,re.I): raise ValueError('invalid or unsafe XML')
    root=ET.fromstring(b)
    if root.tag!='package': raise ValueError('not preset package')
    return root

def schema(root, module):
    arcs=root.findall('./archives/archive');client=module+'-preset'
    selected=[a for a in arcs if a.get('client_id')==client]
    if len(selected)!=1 or sum(x.get('id')==client for x in root.findall('./manifest/client'))!=1:raise ValueError('inconsistent client identity')
    sections=selected[0].findall('./section[@id="ParameterValues"]')
    if len(sections)!=1:raise ValueError('missing or duplicate state section')
    fields={}
    for e in sections[0]:
        if e.tag!='entry':raise ValueError('unexpected state entry')
        key,typ=e.get('id'),e.get('type')
        if not key or not typ or key in fields or len(key)>256 or len(typ)>64:raise ValueError('invalid or duplicate field')
        fields[key]=typ
    return fields

def module_schema(root, known):
    ids=[a.get('client_id') for a in root.findall('./archives/archive') if a.get('client_id','').endswith('-preset')]
    if len(ids)!=1 or ids[0][:-7] not in known:raise ValueError('unknown or ambiguous embedded client')
    mid=ids[0][:-7];return mid,schema(root,mid)

def read_entry(z, name, max_size=2*1024*1024):
    i=z.getinfo(name)
    if i.flag_bits&1 or not 0<i.file_size<=max_size:raise ValueError('invalid archive entry')
    return z.read(i)

def preset_audit(manifest_path, paths):
    manifest=json.loads(Path(manifest_path).read_text());prior=fingerprint(paths,manifest);data={};rack=[];seen=collections.Counter()
    with io.BufferedReader(Segments(paths)) as f,zipfile.ZipFile(f) as z:
        if len(z.namelist())!=manifest['zip_entry_count'] or len(set(z.namelist()))!=len(z.namelist()):raise ValueError('archive count or duplicate')
        for name in z.namelist():
            if not name.endswith('/Resources/moduleInfo.json'):continue
            d=json.loads(read_entry(z,name,65536));mid=d['ModuleId'];n=d['FileName']
            if mid in data or n in [r['name'] for r in data.values()]:raise ValueError('duplicate module')
            data[mid]={'name':n,'standalone':[],'embedded':[]}
        if len(data)!=31:raise ValueError('module inventory mismatch')
        for name in z.namelist():
            if not name.endswith('.epf'):continue
            p=PurePosixPath(name).parts
            if len(p)<5 or p[:2]!=('Virtual Mix Rack','Presets'):raise ValueError('unexpected preset path')
            root=bounded_xml(read_entry(z,name));seen['files']+=1
            if p[2]=='Modules':
                mid,fields=module_schema(root,data)
                if p[3]!=data[mid]['name']:raise ValueError('standalone directory mismatch')
                data[mid]['standalone'].append(fields);seen['standalone']+=1
            elif p[2]=='Virtual Mix Rack':
                rack.append(schema(root,'VMXR'));seen['rack']+=1
                slot_sections=[s for s in root.findall('./archives/archive[@client_id="VMXR-modules-preset"]/section') if s.get("id") in ("SlotPresets","SlotStates")]
                if len(slot_sections)!=1:raise ValueError("ambiguous slot schema")
                seen[slot_sections[0].get("id")]+=1
                nodes=list(slot_sections[0])
                if len(nodes)!=8 or {n.get('id') for n in nodes}!={'Slot'+c for c in 'ABCDEFGH'}:raise ValueError('invalid slot inventory')
                for node in nodes:
                    if node.get('type')!='string' or 'value' not in node.attrib:raise ValueError('invalid slot record')
                    v=node.get('value')
                    if not v:seen['empty_slots']+=1;continue
                    if slot_sections[0].get("id")=="SlotStates":
                        # Different serialized state format, not a preset ParameterValues map.
                        bounded_xml(v);seen["separate_state_records"]+=1;continue
                    mid,fields=module_schema(bounded_xml(v),data);data[mid]['embedded'].append(fields);seen['embedded']+=1
            else:raise ValueError('unknown preset scope')
    if fingerprint(paths,manifest)!=prior:raise ValueError('archive changed')
    def summarize(records):
        types=collections.defaultdict(set);patterns=collections.Counter()
        for r in records:
            for k,v in r.items():types[k].add(v)
            patterns[digest(json.dumps(sorted(r.items()),separators=(',',':')).encode())]+=1
        numeric=sorted(k for k,v in types.items() if v=={'float64'})
        return {'records':len(records),'numeric_float64_fields':len(numeric),'all_typed_fields':len(types),'schema_variants':len(patterns),'type_conflicts':sum(len(v)>1 for v in types.values()),'schema_hashes':dict(sorted(patterns.items()))},numeric
    rows=[];local={}
    for d in sorted(data.values(),key=lambda d:d['name']):
        s,ks=summarize(d['standalone']);e,ke=summarize(d['embedded']);a,k=summarize(d['standalone']+d['embedded'])
        rows.append({'module':d['name'],'standalone':s,'embedded':e,'combined':a,'fields_in_both_sources':len(set(ks)&set(ke))});local[d['name']]=k
    summary={'scope':'Serialized field names/types only, not public host IDs, current parameter values, ranges, or DSP. No preset values or private names emitted.','archive_sha256':prior[1],'counts':dict(seen),'modules':rows,'rack_schema':summarize(rack)[0]}
    return summary,local

def verified_pe(raw,expected,records=None):
    sha=digest(raw)
    if sha!=expected:raise ValueError('binary fingerprint mismatch')
    meta=pe_metadata(raw)
    if records is not None and meta['unwind_records_raw']!=records:raise ValueError('exception count mismatch')
    return {'sha256':sha,'bytes':len(raw),**meta}

def external_audit(root,plan):
    rows=[];root=Path(root)
    for line in Path(plan).read_text().splitlines():
        name,sha,n=line.split('|');p=root/name
        if p.is_symlink() or not p.is_file() or Path(name).name!=name:raise ValueError('invalid input path')
        rows.append({'name':name,**verified_pe(p.read_bytes(),sha,int(n))})
    if len(rows)!=13 or len({r['sha256'] for r in rows})!=13:raise ValueError('external inventory count')
    evo=verified_pe((root/'Auto-Tune_Evo_VST.dll').read_bytes(),'278d03b4a88fe6ef59b48e5c1f70bc921b3ae530ea672879ef2ae21f0ce873d5')
    p=root/'Fruity Flangus.zip';raw=p.read_bytes()
    if digest(raw)!='621a9c265903bf2c0d174c33e2379935e5a56df045f1c3f682d43f59b0bfcf31':raise ValueError('Flangus archive mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        flang=verified_pe(read_entry(z,'Fruity Flangus/Fruity Flangus_x64.dll',8*1024*1024),'a50a746189b267a682e63993249247a4ba73b3fbff01a7fd3d4070053ec1a0c1',11871)
    shell=verified_pe((root/'WaveShell1-VST3 15.0_x64.vst3').read_bytes(),'a3fb233756abe58c87dbf5ee13ee44dba83322dba767e85161659b310fde28d8')
    return {'scope':'Fresh static exact-hash metadata; no host or runtime DSP claims. WaveShell is not IR1 processor identity.','external':rows,'legacy':[{'name':'Auto-Tune Evo',**evo},{'name':'Fruity Flangus',**flang}],'container':shell}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('manifest');p.add_argument('parts',nargs='+');p.add_argument('--binary-root',required=True);p.add_argument('--plan',required=True);p.add_argument('--output',required=True);p.add_argument('--local-field-names');a=p.parse_args()
    pres,local=preset_audit(a.manifest,a.parts);out={'presets':pres,'binaries':external_audit(a.binary_root,a.plan)}
    with Path(a.output).open('x') as f:json.dump(out,f,indent=2,allow_nan=False);f.write('\n')
    if a.local_field_names:
        with Path(a.local_field_names).open('x') as f:json.dump(local,f,indent=2);f.write('\n')
