"""Bounded aggregate-only static decoder samples of recovered x64 corpus files."""
import argparse, collections, hashlib, json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from vmr_scope_census import survey_one
from family_audit import verified_pe

def run(root,plan):
    root=Path(root);rows=[];shapes=collections.defaultdict(list);totals=collections.Counter()
    specs=[line.split('|') for line in Path(plan).read_text().splitlines()]
    if len(specs)!=13 or len({r[0] for r in specs})!=13:raise ValueError('invalid target list')
    def one(spec):
        name,sha,n=spec
        if Path(name).name!=name:raise ValueError('invalid name')
        path=root/name
        if path.is_symlink() or not path.is_file():raise ValueError('invalid input')
        raw=path.read_bytes();verified_pe(raw,sha,int(n))
        try:
            r=survey_one(raw,name,{name:(sha,[])})
        except ValueError as e:
            if str(e)!="ambiguous metadata extent":raise
            r={"name":name,"sha256":sha,"runtime_records":int(n),"windows":[],"status":"ordinary .text mapping not uniquely available; no alternate section analysis"}
        if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError('binary changed')
        return r
    with ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(one,specs):
            rows.append(r); print(r['name'],len(r['windows']),flush=True)
    for r in rows:
        for w in r['windows']:
            shape=w.pop('shape');totals.update({k:w[k] for k in ('bytes','agreed_sites','agreed_span_bytes','agreed_fp_sites','mnemonic_or_span_disagreement','one_decoder_only')});totals['windows']+=1
            if shape and w['agreed_fp_sites']>=8:shapes[shape].append((r['name'],w))
    groups=0
    for matches in shapes.values():
        if len({n for n,_ in matches})>=2:
            groups+=1
            for _,w in matches:w['cross_module_shape_flag']=True
    for r in rows:
        for w in r['windows']:w.setdefault('cross_module_shape_flag',False)
    totals['high_arithmetic_windows']=sum(w['agreed_fp_sites']>=8 for r in rows for w in r['windows'])
    totals['cross_module_flagged_windows']=sum(w['cross_module_shape_flag'] for r in rows for w in r['windows'])
    return {'scope':'Read-only static bounded sampling, historical overlap possible, no instruction operands, no execution, no runtime or DSP identification; Trackspacer recreation remains excluded.','plan_sha256':hashlib.sha256(Path(plan).read_bytes()).hexdigest(),'modules':rows,'totals':dict(totals),'shape_groups':groups}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('plan');p.add_argument('output');a=p.parse_args();r=run(a.root,a.plan)
    with Path(a.output).open('x') as f:json.dump(r,f,indent=2);f.write('\n')
    print(r['totals'])
