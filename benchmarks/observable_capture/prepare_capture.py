"""Create incomplete owner declaration templates and seal actual exported file hashes.
Never supplies guessed readback, authorization, or alignment claims.
"""
import argparse, json
from pathlib import Path
import observable_audio as oa


def write_new(path,value):
    with Path(path).open('x',encoding='utf8') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')


def template(plan,probes,target,family,out):
    rows=oa.read_json(plan)['targets'];p=oa.read_json(Path(probes)/'manifest.json');matches=[r for r in rows if r['target']==target]
    if len(matches)!=1 or matches[0]['capture_status']!='ready_for_declared_audio_capture' or family not in matches[0]['families']:raise ValueError('target needs separate capture route or probe family')
    r=matches[0];sources={k:next(q['sha256'] for q in p['probes'] if (q['family'],q['stimulus'])==(family,k)) for k in oa.STIMULI}
    d=dict(schema=1,scope='owner_declared_reference',target=target,processor=None,version=None,host=None,host_component=None,target_stage=None,alignment_note=None,binary_sha256=r['binary_sha256'],identity_kind='processor',authorized=False,isolated=False,fresh_reset=False,no_normalization=False,full_readback=False,active_timeline_aligned=False,family=family,rate=p['rate'],reported_latency_samples=None,tested_control=None,states={'low':{},'high':{}},state_inventory_sha256=None,bypass={k:None for k in oa.STIMULI},renders=[])
    for k in oa.STIMULI:
        for s in oa.SETTINGS:
            for t in oa.TAKES:d['renders'].append(dict(setting=s,stimulus=k,take=t,block_size=512 if t=='alternate_block' else 64,reset=False,reported_latency_samples=None,source_sha256=sources[k],sha256=None,before={},after={}))
    write_new(out,d);return d


def seal(plan,probes,captures,decl,out):
    # Compute only objective file/inventory hashes. No state, reset, authorization or timing assertion is supplied by the tool.
    import hashlib, tempfile
    d=oa.read_json(decl);root=Path(captures);d['state_inventory_sha256']=hashlib.sha256(json.dumps(sorted(d['states']['low']),separators=(',',':')).encode()).hexdigest();oa.validate_identity(d);oa.validate_target(d,plan)
    for k in oa.STIMULI:
        p=root/f'bypass_{k}.wav';d['bypass'][k]=oa.digest(p)
    for r in d['renders']:
        s,k,t=(r['setting'],r['stimulus'],r['take'])
        if s not in oa.SETTINGS or k not in oa.STIMULI or t not in oa.TAKES:raise ValueError('invalid render identity')
        r['sha256']=oa.digest(root/f'{s}_{k}_{t}.wav')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'declaration.json';write_new(p,d);result=oa.analyze(probes,captures,p,target_plan=plan)
    write_new(out,d);return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True);a=sub.add_parser('template');a.add_argument('plan');a.add_argument('probes');a.add_argument('target');a.add_argument('family');a.add_argument('output');a=sub.add_parser('seal');a.add_argument('plan');a.add_argument('probes');a.add_argument('captures');a.add_argument('declaration');a.add_argument('output');args=p.parse_args()
    r=template(args.plan,args.probes,args.target,args.family,args.output) if args.cmd=='template' else seal(args.plan,args.probes,args.captures,args.declaration,args.output);print(json.dumps(r,indent=2,allow_nan=False))
