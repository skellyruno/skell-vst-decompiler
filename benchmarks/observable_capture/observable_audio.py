"""Read-only, owner-exported public-control response audit. No plugin loading.

Screen qualified WAV cohorts; never infer an algorithm or remove creative delay.
All thresholds are explicit diagnostic tolerances, not subjective quality gates.
"""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path
import numpy as np
import soundfile as sf

FAMILIES=('dynamics','eq','color','gate','clip','stereo','pitch','modulation','rack','convolution')
RATES=(44100,48000,96000)
STIMULI=('calibration','holdout')
SETTINGS=('low','high')
TAKES=('a','b','alternate_block')
SHA=re.compile(r'[0-9a-f]{64}\Z')
ID=re.compile(r'[A-Za-z0-9_.:-]{1,128}\Z')


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def valid_sha(s):return isinstance(s,str) and SHA.fullmatch(s) is not None


def read_json(p):
    p=Path(p)
    if p.is_symlink() or not p.is_file() or p.stat().st_size>2**20:raise ValueError('invalid JSON path or size')
    return json.loads(p.read_text(encoding='utf8'))


def rms(x):return np.sqrt(np.mean(x*x,axis=0))


def probe(family,fs,kind):
    if family not in FAMILIES or fs not in RATES or kind not in STIMULI:raise ValueError('unknown probe')
    held=kind=='holdout'; n=fs*(6 if family=='convolution' else 3); t=np.arange(n)/fs
    f=997 if not held else 613; g=401 if not held else 271
    x=np.zeros((n,2),np.float64)
    if family in ('dynamics','gate'):
        # six half-second plateaus, low/high/silence and a different held-out order.
        levels=([.005,.25,.02,.7,.05,0] if not held else [.7,.015,.3,.005,.12,0])
        env=np.repeat(levels,fs//2);env=np.pad(env,(0,n-len(env)))
        x[:,0]=env*np.sin(2*np.pi*f*t);x[:,1]=.7*env*np.cos(2*np.pi*g*t)
    elif family=='convolution':
        x[fs//4,0]=.4;x[fs//2,1]=-.3
        if held:x[fs+fs//4,1]=.2
    elif family=='pitch':
        # Stable notes with leading/trailing silence; not a pitch detector ground truth on real vocals.
        hz=220 if not held else 329.63; t0=t[fs//4:2*fs]; env=np.minimum(1,np.minimum((t0-t0[0])*30,(t0[-1]-t0)*30))
        y=.26*env*(np.sin(2*np.pi*hz*t0)+.25*np.sin(4*np.pi*hz*t0))
        x[fs//4:2*fs]=np.column_stack((y,.8*y))
    elif family=='modulation':
        x[:,0]=.24*np.sin(2*np.pi*f*t);x[:,1]=.2*np.sin(2*np.pi*g*t)
    elif family in ('color','clip'):
        env=np.where(t<1,.12,np.where(t<2,.7,0.))
        x[:,0]=env*np.sin(2*np.pi*f*t);x[:,1]=.8*env*np.sin(2*np.pi*g*t)
    elif family=='eq':
        # Coherent tone bank with low and high level sections.
        freqs=(100,350,1000,3000,7000) if not held else (137,503,1501,4501,10001)
        a=sum(np.sin(2*np.pi*h*t+.13*i) for i,h in enumerate(freqs))
        x[:,0]=.045*a;x[:,1]=.035*np.roll(a,19)
    elif family=='stereo':
        x[:,0]=.22*np.sin(2*np.pi*f*t)+.1*np.sin(2*np.pi*g*t)
        x[:,1]=.22*np.sin(2*np.pi*f*t)-.1*np.sin(2*np.pi*g*t)
    else:
        rng=np.random.default_rng(818+int(held)); x[:2*fs]=.17*rng.uniform(-1,1,(2*fs,2))
    # Preserve exact coherent portions; no post-normalization.
    assert np.max(abs(x))<=1
    return x.astype(np.float32)


def generate(root,fs):
    root=Path(root);root.mkdir(parents=True,exist_ok=False);rows=[]
    for family in FAMILIES:
        for kind in STIMULI:
            x=probe(family,fs,kind);p=root/f'{family}_{kind}.wav';sf.write(p,x,fs,subtype='FLOAT')
            rows.append(dict(family=family,stimulus=kind,file=p.name,frames=len(x),sha256=digest(p)))
    m=dict(schema=1,rate=fs,probes=rows,scope='original synthetic stereo stimuli; no vendor data')
    (root/'manifest.json').write_text(json.dumps(m,indent=2)+'\n');return m


def audio(path,fs,n,sha):
    p=Path(path)
    if not valid_sha(sha) or p.is_symlink() or not p.is_file() or p.stat().st_size>64*2**20 or digest(p)!=sha:raise ValueError('WAV identity mismatch')
    info=sf.info(p)
    if info.format not in ('WAV','WAVEX') or info.samplerate!=fs or info.channels!=2 or info.frames!=n:raise ValueError('WAV dimensions mismatch')
    x,_=sf.read(p,always_2d=True,dtype='float64')
    if not np.isfinite(x).all() or np.max(abs(x))>64 or digest(p)!=sha:raise ValueError('nonfinite, out of bounds, or modified WAV')
    return x


def parameters(p):
    if not isinstance(p,dict) or not 1<=len(p)<=2048 or any(not isinstance(k,str) or not ID.fullmatch(k) or type(v) not in (float,int) or not math.isfinite(v) or not 0<=v<=1 for k,v in p.items()):raise ValueError('invalid full normalized control inventory')
    return p


def validate_identity(d):
    if d.get('schema')!=1 or d.get('scope') not in ('owned_fixture','owner_declared_reference'):raise ValueError('invalid session scope')
    for k in ('processor','version','host','host_component','target_stage','alignment_note'):
        if not isinstance(d.get(k),str) or not 1<=len(d[k].strip())<=1024:raise ValueError('missing identity/alignment: '+k)
    if not valid_sha(d.get('binary_sha256')) or not valid_sha(d.get('state_inventory_sha256')):raise ValueError('missing binary/control inventory digest')
    if d['scope']=='owner_declared_reference' and d.get('identity_kind')!='processor':raise ValueError('container not an identified processor')
    for k in ('authorized','isolated','fresh_reset','no_normalization','full_readback','active_timeline_aligned'):
        if d.get(k) is not True:raise ValueError('required declaration: '+k)
    if d.get('family') not in FAMILIES or d.get('rate') not in RATES:raise ValueError('unsupported family or rate')
    if type(d.get('reported_latency_samples')) is not int or not 0<=d['reported_latency_samples']<=2*d['rate']:raise ValueError('invalid declared latency')
    control=d.get('tested_control'); states=d.get('states')
    if not isinstance(states,dict) or set(states)!=set(SETTINGS):raise ValueError('expected two distinct settings')
    lo,hi=(parameters(states[k]) for k in SETTINGS)
    if set(lo)!=set(hi) or control not in lo or lo[control]>=hi[control] or any(abs(lo[k]-hi[k])>1e-6 for k in lo if k!=control):raise ValueError('exactly one increasing public control may change')
    # Inventory digest is the canonical list of observed public control identifiers, not vendor preset schema.
    inv=hashlib.sha256(json.dumps(sorted(lo),separators=(',',':')).encode()).hexdigest()
    if inv!=d['state_inventory_sha256']:raise ValueError('control inventory digest mismatch')


def measure(family,fs,x,y,kind):
    # Report observable statistics only, no automatic topology identification.
    a=x[fs:2*fs]; b=y[fs:2*fs]; r=rms(b); xr=rms(a)
    d={'rms':r.tolist(),'input_rms':xr.tolist(),'peak':float(np.max(abs(y))),'tail_rms':rms(y[-fs:]).tolist()}
    if family in ('dynamics','gate'):
        d['plateau_gain_db']=[]
        for j in range(6):
            i=int((j*.5+.35)*fs); e=int((j*.5+.5)*fs); u=rms(x[i:e]);v=rms(y[i:e]);d['plateau_gain_db'].append([float(20*np.log10(max(q,1e-15)/p)) if p>1e-8 else None for p,q in zip(u,v)])
    elif family in ('eq','color','clip','modulation'):
        X=np.fft.rfft(a,axis=0)*2/fs;Y=np.fft.rfft(b,axis=0)*2/fs
        if family=='eq':
            freqs=(100,350,1000,3000,7000) if kind=='calibration' else (137,503,1501,4501,10001)
            d['tone_response']=[dict(hz=f,gain_db=(20*np.log10(np.maximum(abs(Y[f]),1e-15)/np.maximum(abs(X[f]),1e-15))).tolist(),phase_rad=np.angle(Y[f]/X[f]).tolist()) for f in freqs]
        else:
            f=997 if kind=='calibration' else 613; g=401 if kind=='calibration' else 271
            d['fundamental_amplitude']=[float(abs(Y[f,0])),float(abs(Y[g,1]))]
            if family=='modulation':
                d['near_carrier_rms']=[float(np.linalg.norm(np.delete(Y[c-20:c+21,j],20))) for j,c in enumerate((f,g))]
            else:
                d['harmonic_amplitudes']=[[float(abs(Y[k*c,j])) for k in range(2,9) if k*c<fs//2] for j,c in enumerate((f,g))]
    elif family=='stereo':
        d['mid_rms']=float(rms((b[:,0]+b[:,1])*.5));d['side_rms']=float(rms((b[:,0]-b[:,1])*.5))
        d['mono_delta_rms']=float(rms(np.mean(b-a,axis=1)))
    elif family=='pitch':
        # Dominant spectral peak is not a general polyphonic pitch estimator.
        s=abs(np.fft.rfft(b*np.hanning(len(b))[:,None],axis=0));ix=np.argmax(s[60:1501],axis=0)+60
        d['dominant_hz']=[int(i) if r[c]>1e-8 else None for c,i in enumerate(ix)]
    elif family=='convolution':
        d['observed_first_samples']=[int(i[0]) if len(i:=np.flatnonzero(abs(y[:,c])>1e-7)) else None for c in range(2)]
        d['observed_last_samples']=[int(i[-1]) if len(i:=np.flatnonzero(abs(y[:,c])>1e-7)) else None for c in range(2)]
        d['tail_energy']=np.sum(y[2*fs:]**2,axis=0).tolist()
    return d


def validate_target(d,plan):
    if plan is None:raise ValueError('reference captures require the exact-fingerprint target plan')
    m=read_json(plan);rows=m.get('targets',[])
    if m.get('schema')!=1 or len(rows)!=47 or len({r['target'] for r in rows})!=47:raise ValueError('invalid target plan')
    r=[r for r in rows if r['target']==d.get('target')]
    if len(r)!=1 or r[0]['capture_status']!='ready_for_declared_audio_capture':raise ValueError('target requires separate identity or capture route')
    row=r[0]
    if not valid_sha(row.get('binary_sha256')) or row['binary_sha256']!=d['binary_sha256'] or d['family'] not in row['families']:raise ValueError('target identity or probe family mismatch')
    return row


def analyze(probes,captures,declaration,*,target_plan=None,repeat_limit=1e-5,block_limit=2e-5,effect_floor=1e-4,repeat_peak_limit=1e-4,block_peak_limit=2e-4):
    if not all(math.isfinite(v) for v in (repeat_limit,block_limit,effect_floor,repeat_peak_limit,block_peak_limit)) or not 0<repeat_limit<=block_limit<=effect_floor<=1 or not repeat_limit<=repeat_peak_limit<=block_peak_limit<=1 or block_peak_limit<block_limit:raise ValueError('invalid screening limits')
    d=read_json(declaration);validate_identity(d)
    if d['scope']=='owner_declared_reference':validate_target(d,target_plan)
    m=read_json(Path(probes)/'manifest.json');fs=d['rate'];fam=d['family'];root=Path(captures)
    if m.get('schema')!=1 or m.get('rate')!=fs:raise ValueError('probe rate mismatch')
    rows=m.get('probes'); keys=[(r['family'],r['stimulus']) for r in rows]
    if len(keys)!=20 or set(keys)!={(f,k) for f in FAMILIES for k in STIMULI}:raise ValueError('incomplete or duplicate probe bank')
    expected={(s,k,t) for s in SETTINGS for k in STIMULI for t in TAKES};rrows=d.get('renders',[])
    seen={(r['setting'],r['stimulus'],r['take']) for r in rrows}
    if len(rrows)!=12 or seen!=expected:raise ValueError('incomplete or duplicate capture cohort')
    outputs={};sources={};byp=d.get('bypass',{});reasons=[]
    if set(byp)!=set(STIMULI):raise ValueError('missing bypass captures')
    for k in STIMULI:
        r=next(r for r in rows if (r['family'],r['stimulus'])==(fam,k));fname=f'{fam}_{k}.wav';n=fs*(6 if fam=='convolution' else 3)
        if r['file']!=fname or r['frames']!=n:raise ValueError('invalid probe row')
        x=audio(Path(probes)/fname,fs,n,r['sha256']);sources[k]=x
        if np.max(abs(x-probe(fam,fs,k)))>2e-7:raise ValueError('probe samples differ from generator beyond float tolerance')
        z=audio(root/f'bypass_{k}.wav',fs,n,byp[k]);
        if np.max(abs(z-x))>2e-6:reasons.append('bypass mismatch: '+k)
        for s in SETTINGS:
            for t in TAKES:
                r0=next(q for q in rrows if (q['setting'],q['stimulus'],q['take'])==(s,k,t))
                if r0.get('source_sha256')!=r['sha256'] or r0.get('reported_latency_samples')!=d['reported_latency_samples'] or r0.get('reset') is not True or r0.get('block_size')!=(512 if t=='alternate_block' else 64):raise ValueError('capture source, reset, latency or block mismatch')
                for label in ('before','after'):
                    p=parameters(r0[label]);state=d['states'][s]
                    if set(p)!=set(state) or any(abs(p[j]-state[j])>1e-5 for j in p):raise ValueError('full readback drift')
                y=audio(root/f'{s}_{k}_{t}.wav',fs,n,r0['sha256']);outputs[s,k,t]=y
                if np.max(abs(y))>1.000001:reasons.append('headroom review: '+s+'/'+k+'/'+t)
    diagnostics=[]
    for s in SETTINGS:
        for k in STIMULI:
            a,b,c=(outputs[s,k,t] for t in TAKES);r=rms(a-b);q=rms(a-c);rp=np.max(abs(a-b),axis=0);qp=np.max(abs(a-c),axis=0)
            if np.any(r>repeat_limit) or np.any(rp>repeat_peak_limit):reasons.append('repeat drift: '+s+'/'+k)
            if np.any(q>block_limit) or np.any(qp>block_peak_limit):reasons.append('block dependence: '+s+'/'+k)
            diagnostics.append(dict(setting=s,stimulus=k,repeat_rms=r.tolist(),alternate_block_rms=q.tolist(),repeat_peak=rp.tolist(),alternate_block_peak=qp.tolist()))
    result=dict(scope=d['scope'],family=fam,processor=d['processor'],reported_latency_samples=d['reported_latency_samples'],rate=fs,diagnostics=diagnostics,limits=dict(repeat=repeat_limit,block=block_limit,effect=effect_floor,repeat_peak=repeat_peak_limit,block_peak=block_peak_limit),status='REVIEW_REQUIRED' if reasons else 'SCREENED_OWNER_DECLARED' if d['scope']=='owner_declared_reference' else 'SCREENED_FIXTURE',reasons=reasons)
    if reasons:return result
    result['observations']=[]
    for k in STIMULI:
        a,b=(outputs[s,k,'a'] for s in SETTINGS);contrast=rms(a-b);peak=np.max(abs(a-b),axis=0)
        result['observations'].append(dict(stimulus=k,contrast_rms=contrast.tolist(),above_floor=(contrast>effect_floor).tolist(),contrast_peak=peak.tolist(),peak_above_resolution=(peak>max(effect_floor,repeat_peak_limit,block_peak_limit)).tolist(),low=measure(fam,fs,sources[k],a,k),high=measure(fam,fs,sources[k],b,k)))
    result['note']='Qualification is finite and owner-declared, not authentication, proof of active alignment, complete control mapping or unique DSP. No latency shift applied.'
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True);g=s.add_parser('generate');g.add_argument('root');g.add_argument('--rate',type=int,default=48000);a=s.add_parser('analyze');a.add_argument('probes');a.add_argument('captures');a.add_argument('declaration');a.add_argument('--target-plan');args=p.parse_args();r=generate(args.root,args.rate) if args.cmd=='generate' else analyze(args.probes,args.captures,args.declaration,target_plan=args.target_plan);print(json.dumps(r,indent=2,allow_nan=False))
