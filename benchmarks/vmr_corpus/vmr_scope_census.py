"""Aggregate-only, read-only static survey of exact VMR archive identities.

Extends the earlier arithmetic survey to previously unsurveyed VMR names.
No operand values, disassembly text, algorithm reconstruction or execution.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import tempfile
import zipfile
from vmr_archive_audit import Segments, fingerprint, pe_metadata

MARKER = re.compile(rb'[\x66\xf2\xf3]?[\x40-\x4f]?\x0f[\x51\x58\x59\x5c\x5d\x5e\x5f]')
LINE = re.compile(r'^\s*([0-9a-fA-F]+):\s+([a-z][a-z0-9_.]*)\b')
FLOAT = re.compile(r'v?(?:add|sub|mul|div|min|max|sqrt)(?:ss|sd|ps|pd)$')


def load_plan(path):
    plan={}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        name,sha,*extents=line.split('|')
        if name in plan or not re.fullmatch('[a-f0-9]{64}',sha) or not name.endswith('.epl') or len(extents)!=2:raise ValueError('bad plan row')
        spans=[]
        for e in extents:
            a,n=e.split(',');a=int(a,0);n=int(n)
            if not 0<=a<2**32 or not 0<n<=8192:raise ValueError('bad excluded span')
            spans.append((a,a+n))
        plan[name]=(sha,spans)
    if len(plan)!=31:raise ValueError('unexpected VMR plan size')
    return plan


def eligible_ranges(raw, sha, excluded):
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('binary fingerprint mismatch')
    pe_metadata(raw)
    p=struct.unpack_from('<I',raw,0x3c)[0];opt=p+24
    machine,nsec=struct.unpack_from('<HH',raw,p+4);osize=struct.unpack_from('<H',raw,p+20)[0]
    if machine!=0x8664 or struct.unpack_from('<H',raw,opt)[0]!=0x20b:raise ValueError('expected x64 PE')
    if osize<144 or struct.unpack_from('<I',raw,opt+108)[0]<4:raise ValueError('exception directory absent')
    base=struct.unpack_from('<Q',raw,opt+24)[0];xr,xs=struct.unpack_from('<II',raw,opt+136)
    if not xr or not xs:raise ValueError('exception directory absent')
    sections=[]
    for i in range(nsec):
        o=opt+osize+40*i;name=raw[o:o+8].rstrip(b'\0');vs,va,rs,fo=struct.unpack_from('<IIII',raw,o+8);flags=struct.unpack_from('<I',raw,o+36)[0];sections.append((name,vs,va,rs,fo,flags))
    mappings=[fo+xr-va for _,vs,va,rs,fo,_ in sections if va<=xr and xr-va+xs<=min(vs,rs)]
    text=[(vs,va,rs,fo) for name,vs,va,rs,fo,flags in sections if name==b'.text' and flags&0x20000000]
    if len(mappings)!=1 or len(text)!=1 or xs%12:raise ValueError('ambiguous metadata extent')
    vs,va,rs,fo=text[0];end=va+min(vs,rs);pos=mappings[0];records=list(struct.iter_unpack('<III',raw[pos:pos+xs]));ranges=[]
    for a,b,_ in records:
        if va<=a<b<=end and 128<=b-a<=4096 and not any(a<y and x<b for x,y in excluded):
            data=raw[fo+a-va:fo+b-va];ranges.append((a,b,fo+a-va,sum(1 for _ in MARKER.finditer(data))))
    ranges.sort();nonoverlap=[];last=-1
    for a,b,off,n in ranges:
        if a>=last:nonoverlap.append((a,b,off,n));last=b
    return base,len(records),nonoverlap


def select(ranges, per_lane=4):
    if type(per_lane) is not int or not 1<=per_lane<=16:raise ValueError('invalid lane size')
    n=len(ranges);k=min(n,per_lane);chosen=[];seen=set()
    for i in range(k):
        a,b,off,markers=ranges[(2*i+1)*n//(2*k)];seen.add((a,b));chosen.append((a,b,off,markers,'stratified'))
    eligible=[r for r in ranges if r[3]>=4 and (r[0],r[1]) not in seen]
    for a,b,off,markers in sorted(eligible,key=lambda r:(-r[3],r[0]))[:per_lane]:chosen.append((a,b,off,markers,'marker_count'))
    return chosen


def parse(text,start,end):
    rows={}
    for l in text.splitlines():
        m=LINE.match(l)
        if not m:continue
        a=int(m[1],16)
        if not start<=a<end:continue
        if a in rows:raise ValueError('duplicate decoder site')
        rows[a]=m[2]
    if not rows or min(rows)!=start:raise ValueError('missing first decoder site')
    return sorted(rows.items())


def compare(gnu,llvm):
    def spans(rows):return {a:(op,b-a) for (a,op),(b,_) in zip(rows,rows[1:]) if 1<=b-a<=15}
    g,l=spans(gnu),spans(llvm);same={a:v for a,v in g.items() if l.get(a)==v};common=g.keys()&l.keys()
    # Hash a relative shape only if both entire inferred sequences match. No operands.
    shape=None
    if len(g)>=16 and g==l and len(g)==len(gnu)-1 and len(l)==len(llvm)-1:
        first=gnu[0][0];shape=hashlib.sha256(repr([(a-first,*v) for a,v in g.items()]).encode('ascii')).hexdigest()
    return {'agreed_sites':len(same),'agreed_span_bytes':sum(v[1] for v in same.values()),'agreed_fp_sites':sum(bool(FLOAT.fullmatch(v[0])) for v in same.values()),'mnemonic_or_span_disagreement':len(common)-len(same),'one_decoder_only':len(g.keys()^l.keys()),'shape':shape}


def decoder(path,start,end,tool):
    args=[tool,'-d','-M','intel','--no-show-raw-insn',f'--start-address={hex(start)}',f'--stop-address={hex(end)}',str(path)]
    r=subprocess.run(args,capture_output=True,text=True,timeout=20,check=True)
    if len(r.stdout)>2_000_000:raise ValueError('decoder output exceeds bound')
    return parse(r.stdout,start,end)


def survey_one(raw,name,plan):
    sha,excluded=plan[name];base,n,ranges=eligible_ranges(raw,sha,excluded);chosen=select(ranges)
    windows=[]
    with tempfile.TemporaryDirectory(prefix='owned_readonly_pe_') as tmp:
        path=Path(tmp)/'input.epl';path.write_bytes(raw)
        for a,b,off,markers,lane in chosen:
            c=compare(decoder(path,base+a,base+b,'objdump'),decoder(path,base+a,base+b,'llvm-objdump'))
            windows.append({'lane':lane,'bytes':b-a,'scope_sha256':hashlib.sha256(raw[off:off+b-a]).hexdigest(),**c})
    return {'name':name,'sha256':sha,'runtime_records':n,'eligible_extents':len(ranges),'windows':windows}


def survey(manifest_path,paths,plan_path):
    m=json.loads(Path(manifest_path).read_text());parts,sha=fingerprint(paths,m);plan=load_plan(plan_path)
    rows=[];shapes=defaultdict(list);scope_paths={}
    with io.BufferedReader(Segments(paths)) as stream,zipfile.ZipFile(stream) as z:
        for p in z.namelist():
            if '/Contents/x64/' in p and p.endswith('.epl'):
                name=PurePosixPath(p).name
                if name in scope_paths:raise ValueError('duplicate module name')
                scope_paths[name]=p
        if set(scope_paths)!=set(plan):raise ValueError('archive names do not match exact plan')
        # FG-2A already received the expanded arithmetic survey on Nov 26.
        names=[n for n in sorted(plan) if n!='FG-2A.epl']
        with ThreadPoolExecutor(max_workers=4) as pool:
            # Limit concurrent decompressed modules; each temporary copy is deleted.
            for start in range(0,len(names),4):
                batch=names[start:start+4];jobs=[]
                for n in batch:
                    info=z.getinfo(scope_paths[n])
                    if not 0<info.file_size<=128*1024*1024 or info.flag_bits&1:raise ValueError('invalid module')
                    jobs.append(pool.submit(survey_one,z.read(info),n,plan))
                for job in jobs:
                    r=job.result();rows.append(r);print(r['name'],len(r['windows']),flush=True)
    if fingerprint(paths,m)!=(parts,sha):raise ValueError('archive changed during survey')
    totals=Counter();groups=Counter()
    for r in rows:
        for w in r['windows']:
            shape=w.pop('shape');totals.update({k:w[k] for k in ('bytes','agreed_sites','agreed_span_bytes','agreed_fp_sites','mnemonic_or_span_disagreement','one_decoder_only')});totals['windows']+=1
            if shape and w['agreed_fp_sites']>=8:shapes[shape].append((r['name'],w))
    for group in shapes.values():
        if len({n for n,_ in group})>=2:
            groups['cross_module_groups']+=1;groups['flagged_windows']+=len(group)
            for _,w in group:w['cross_module_shape_flag']=True
    for r in rows:
        for w in r['windows']:w.setdefault('cross_module_shape_flag',False)
    totals['high_arithmetic_windows']=sum(w['agreed_fp_sites']>=8 for r in rows for w in r['windows'])
    totals['remaining_high_arithmetic_windows']=sum(w['agreed_fp_sites']>=8 and not w['cross_module_shape_flag'] for r in rows for w in r['windows'])
    return {'scope':'Aggregate-only static sampling; not DSP recognition or new runtime coverage. Excludes two known wrapper extents per module and FG-2A; other historical overlap possible. Raw marker bias; inferred spans, terminal sites excluded. Shared shapes ignore operands and do not establish common code or semantics.', 'archive_sha256':sha,'plan_sha256':hashlib.sha256(Path(plan_path).read_bytes()).hexdigest(),'modules':rows,'totals':dict(totals),'shape_flags':dict(groups)}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('manifest');p.add_argument('parts',nargs='+');p.add_argument('--plan',required=True);p.add_argument('--output',required=True);a=p.parse_args();r=survey(a.manifest,a.parts,a.plan)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({'totals':r['totals'],'shapes':r['shape_flags']}))
