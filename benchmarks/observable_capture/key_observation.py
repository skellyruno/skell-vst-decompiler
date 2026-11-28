"""Original tonal cadence probes for owner-reported key detection (not audio parity).
Expected key means compositional intent, not proof of unambiguous musical perception.
Never loads Auto-Key or other vendor code.
"""
import argparse,json
from pathlib import Path
import numpy as np
import soundfile as sf
from observable_audio import digest,read_json,valid_sha
ROOTS=(0,2,5,7,9,11)
MODES=('major','minor')
AUTO_KEY_SHA='5b75ab74781e4108b09d035a4a140e714da648968d64114f9337d76598a42dbc'


def generate(folder,fs=48000):
    if fs not in (44100,48000,96000):raise ValueError('unsupported sample rate')
    root=Path(folder);root.mkdir(parents=True,exist_ok=False);rows=[]
    for tonic in ROOTS:
        for mode in MODES:
            third=4 if mode=='major' else 3
            progression=((0,third,7),(5,9 if mode=='major' else 8,12),(7,11,14),(0,third,7),(0,third,7),(7,11,14),(0,third,7),(0,third,7))
            t=np.arange(fs)/fs;env=np.minimum(1,np.minimum(t*25,(1-t)*25));a=[]
            for chord in progression:
                # Original deterministic synthesis. Strong tonic bass plus voiced triad.
                y=np.zeros(fs)
                for i,interval in enumerate((chord[0]-12,*chord)):
                    hz=440*2**((60+tonic+interval-69)/12)
                    y+=(.1 if i==0 else .045)*(np.sin(2*np.pi*hz*t)+.22*np.sin(4*np.pi*hz*t))
                a.append(y*env)
            x=np.concatenate(a);p=root/f'key_{tonic:02}_{mode}.wav';sf.write(p,np.column_stack((x,x)),fs,subtype='FLOAT');rows.append(dict(id=p.stem,file=p.name,sha256=digest(p),frames=len(x),intended_tonic=tonic,intended_mode=mode))
    m=dict(schema=1,rate=fs,cases=rows,scope='Original synthetic major/minor cadences; labels are intended tonal centers, not a ground truth for ambiguous real music.')
    (root/'manifest.json').write_text(json.dumps(m,indent=2)+'\n');return m


def screen(probes,declaration):
    root=Path(probes);m=read_json(root/'manifest.json');d=read_json(declaration)
    if m['schema']!=1 or m.get('rate') not in (44100,48000,96000) or d.get('schema')!=1 or d.get('binary_sha256')!=AUTO_KEY_SHA or d.get('authorized') is not True or d.get('fresh_reset') is not True or d.get('same_settings') is not True:raise ValueError('missing licensed host and exact binary declarations')
    for k in ('processor','version','host','settings','observation_method'):
        if not isinstance(d.get(k),str) or not d[k].strip():raise ValueError('missing observation declaration')
    cases=m['cases'];ids={r['id'] for r in cases}
    if len(cases)!=12 or ids!={f'key_{t:02}_{s}' for t in ROOTS for s in MODES}:raise ValueError('incomplete key case manifest')
    for r in cases:
        p=root/(r['id']+'.wav')
        expected_tonic=int(r['id'].split('_')[1]);expected_mode=r['id'].split('_')[2]
        if r.get('intended_tonic')!=expected_tonic or r.get('intended_mode')!=expected_mode or r['file']!=p.name or p.is_symlink() or not p.is_file() or p.stat().st_size>16*2**20 or not valid_sha(r['sha256']) or digest(p)!=r['sha256']:raise ValueError('key source or intended label mismatch')
        info=sf.info(p)
        if info.format not in ('WAV','WAVEX') or info.samplerate!=m['rate'] or info.channels!=2 or info.frames!=8*m['rate'] or r['frames']!=info.frames:raise ValueError('key source dimensions mismatch')
    obs=d.get('observations',[]);keys={(r['id'],r['take']) for r in obs}
    if len(obs)!=24 or keys!={(k,t) for k in ids for t in ('a','b')}:raise ValueError('missing/duplicate key observations')
    rows=[]
    for c in cases:
        values=[]
        for t in ('a','b'):
            r=next(q for q in obs if (q['id'],q['take'])==(c['id'],t));tonic,mode=r.get('tonic'),r.get('mode')
            if r.get('source_sha256')!=c['sha256'] or not valid_sha(r.get('observation_evidence_sha256')):raise ValueError('missing source/evidence identity')
            ext=r.get('evidence_extension')
            if ext not in ('png','json'):raise ValueError('missing evidence format')
            ep=Path(declaration).parent/'evidence'/f"{c['id']}_{t}.{ext}"
            if ep.is_symlink() or not ep.is_file() or ep.stat().st_size>16*2**20 or digest(ep)!=r['observation_evidence_sha256']:raise ValueError('observation evidence missing or changed')
            if (tonic is None)!=(mode is None) or (tonic is not None and (type(tonic) is not int or not 0<=tonic<=11 or mode not in MODES)):raise ValueError('invalid observed key')
            values.append((tonic,mode))
        rows.append(dict(id=c['id'],repeat_agreement=values[0]==values[1],agrees_with_intended=values[0]==values[1]==(c['intended_tonic'],c['intended_mode']),unknown=any(v[0] is None for v in values)))
    return dict(scope='Owner-declared observation, local evidence files hash-checked, not authenticated or interpreted. No vendor execution, protection analysis or real-song key accuracy claim.',cases=len(rows),repeat_agreement=sum(r['repeat_agreement'] for r in rows),intended_agreement=sum(r['agrees_with_intended'] for r in rows),unknown=sum(r['unknown'] for r in rows),rows=rows)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True);g=s.add_parser('generate');g.add_argument('folder');g.add_argument('--rate',type=int,default=48000);a=s.add_parser('screen');a.add_argument('probes');a.add_argument('declaration');args=p.parse_args();print(json.dumps(generate(args.folder,args.rate) if args.cmd=='generate' else screen(args.probes,args.declaration),indent=2))
