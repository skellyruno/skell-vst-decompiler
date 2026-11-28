"""Exercise capture qualification using independent built-ins and known-answer DSP.
Synthetic fixture declarations are not commercial host observations. No vendor loading.
"""
import argparse, hashlib, json, tempfile
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve
import pedalboard as pb
import observable_audio as oa


def render(fam,x,fs,value,block):
    v=np.ascontiguousarray(x.T,dtype=np.float32)
    s=float(value)
    if fam=='stereo':
        m=x.mean(axis=1);side=(x[:,0]-x[:,1])*.5*(.5+s);return np.column_stack((m+side,m-side))
    if fam=='convolution':
        h=np.zeros(fs*3+1);h[0]=.6;h[round(.081*fs)]=.2*s;h[round(.7*fs)]=-.15*s;h[round(2.7*fs)]=.08*s
        return np.column_stack([fftconvolve(x[:,j],h)[:len(x)] for j in (0,1)])
    makers={
        'dynamics':lambda:[pb.Compressor(threshold_db=-12-24*s,ratio=4,attack_ms=10,release_ms=80)],
        'eq':lambda:[pb.PeakFilter(cutoff_frequency_hz=1000,gain_db=6*s,q=.8)],
        'color':lambda:[pb.Distortion(drive_db=6*s),pb.Gain(gain_db=-6)],
        'gate':lambda:[pb.NoiseGate(threshold_db=-55+35*s,ratio=8,attack_ms=3,release_ms=30)],
        'clip':lambda:[pb.Clipping(threshold_db=-18+12*s)],
        'pitch':lambda:[pb.PitchShift(semitones=2+5*s)],
        'modulation':lambda:[pb.Chorus(rate_hz=1.,depth=.1+.5*s,mix=.4,feedback=.1)],
        'rack':lambda:[pb.PeakFilter(cutoff_frequency_hz=2000,gain_db=6*s,q=.8),pb.Compressor(threshold_db=-24,ratio=3),pb.Gain(gain_db=-3)]}
    fx=pb.Pedalboard(makers[fam]());return fx(v,fs,buffer_size=block,reset=True).T


def cohort(probes,root,fam,fs,renderer=render,*,host=None):
    root.mkdir();p=oa.read_json(probes/'manifest.json');by={(r['family'],r['stimulus']):r for r in p['probes']}
    states={'low':{'test_control':.25},'high':{'test_control':.75}}
    ident=oa.digest(Path(__file__))
    d=dict(schema=1,scope='owned_fixture',processor='Independent '+fam,version='1',host='Pedalboard '+pb.__version__+' / original math',host_component='fixture',target_stage='isolated output',alignment_note='Synthetic fixture test declaration; no commercial active alignment claim',binary_sha256=ident,identity_kind='processor',authorized=True,isolated=True,fresh_reset=True,no_normalization=True,full_readback=True,active_timeline_aligned=True,family=fam,rate=fs,reported_latency_samples=0,tested_control='test_control',states=states,state_inventory_sha256=hashlib.sha256(b'["test_control"]').hexdigest(),renders=[],bypass={})
    if host:d.update(host)
    for k in oa.STIMULI:
        r=by[fam,k];x,_=sf.read(probes/r['file'],always_2d=True,dtype='float32');q=root/f'bypass_{k}.wav';sf.write(q,x,fs,subtype='FLOAT');d['bypass'][k]=oa.digest(q)
        for s in oa.SETTINGS:
            for t in oa.TAKES:
                block=512 if t=='alternate_block' else 64
                y=renderer(fam,x,fs,states[s]['test_control'],block)
                if host:y,pre,post=y
                else:pre=post=states[s]
                q=root/f'{s}_{k}_{t}.wav';sf.write(q,y,fs,subtype='FLOAT')
                d['renders'].append(dict(setting=s,stimulus=k,take=t,block_size=block,reset=True,reported_latency_samples=d['reported_latency_samples'],source_sha256=r['sha256'],sha256=oa.digest(q),before=pre,after=post))
    path=root/'declaration.json';path.write_text(json.dumps(d,indent=2)+'\n');return path


def run(output,owned=None):
    if pb.__version__!='0.9.23':raise ValueError('expected tested host version')
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for fs in oa.RATES:
            probes=root/str(fs);oa.generate(probes,fs)
            for fam in oa.FAMILIES:
                folder=root/f'{fs}_{fam}';d=cohort(probes,folder,fam,fs);r=oa.analyze(probes,folder,d);rows.append(r)
                print(fs,fam,r['status'],r['reasons'],flush=True)
        # Owned actual plugin, fingerprint verified before loading. Do not load arbitrary binaries.
        if owned:
            plugin=Path(owned).resolve();module=plugin/'Contents/x86_64-linux/Skell DSP Research AB.so'
            if plugin.name!='Skell DSP Research AB.vst3' or oa.digest(module)!='41714fbcadd8e24e8b0fcb128ad368d95593a440ea96dfa18993581add680eb4':raise ValueError('not the verified owned research fixture')
            # Use the same known binary for each take; obtain actual public host readback.
            fx=pb.load_plugin(str(plugin));fx.mode='Staged 16x';fx.drive=3.;fx.width=.5
            def read(fx):return {k:float(v.raw_value) for k,v in fx.parameters.items()}
            lo=read(fx);fx.drive=9.;hi=read(fx);assert set(lo)==set(hi) and lo['drive']<hi['drive']
            # Independent actual owned-cohort generation below; no false declaration of alias IDs.
            for fs in oa.RATES:
                fam='clip';probes=root/str(fs);folder=root/f'owned_{fs}';folder.mkdir();p=oa.read_json(probes/'manifest.json');by={(r['family'],r['stimulus']):r for r in p['probes']};states={'low':lo,'high':hi}
                d=dict(schema=1,scope='owned_fixture',processor=fx.name,version=str(fx.version),host='Pedalboard '+pb.__version__,host_component='owned VST3',target_stage='isolated output',alignment_note='Owned fixture fixed latency previously impulse checked; host compensation retained. No automatic shift.',binary_sha256=oa.digest(module),identity_kind='processor',authorized=True,isolated=True,fresh_reset=True,no_normalization=True,full_readback=True,active_timeline_aligned=True,family=fam,rate=fs,reported_latency_samples=65,tested_control='drive',states=states,state_inventory_sha256=hashlib.sha256(json.dumps(sorted(lo),separators=(',',':')).encode()).hexdigest(),renders=[],bypass={})
                for k in oa.STIMULI:
                    r=by[fam,k];x,_=sf.read(probes/r['file'],always_2d=True,dtype='float32');q=folder/f'bypass_{k}.wav';fx.mode='Dry';z=fx(x.T.copy(),fs,buffer_size=64,reset=True).T;assert fx.reported_latency_samples==65;sf.write(q,z,fs,subtype='FLOAT');d['bypass'][k]=oa.digest(q)
                    for s in oa.SETTINGS:
                        for t in oa.TAKES:
                            block=512 if t=='alternate_block' else 64;fx.mode='Staged 16x';fx.drive=3. if s=='low' else 9.;pre=read(fx);y=fx(x.T.copy(),fs,buffer_size=block,reset=True).T;post=read(fx);assert fx.reported_latency_samples==65
                            q=folder/f'{s}_{k}_{t}.wav';sf.write(q,y,fs,subtype='FLOAT');d['renders'].append(dict(setting=s,stimulus=k,take=t,block_size=block,reset=True,reported_latency_samples=65,source_sha256=r['sha256'],sha256=oa.digest(q),before=pre,after=post))
                path=folder/'declaration.json';path.write_text(json.dumps(d,indent=2)+'\n');res=oa.analyze(probes,folder,path);rows.append(res);print(fs,'owned',res['status'],res['reasons'],flush=True)
    report=dict(scope='Independent synthetic fixture and optional fingerprint-verified owned VST3 only. No commercial capture.',fixture_cohorts=30,owned_cohorts=3 if owned else 0,capture_renders=12*len(rows),bypass_renders=2*len(rows),rows=rows)
    Path(output).write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('cohorts',len(rows),'screened',sum(r['status']=='SCREENED_FIXTURE' for r in rows),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');p.add_argument('--owned');a=p.parse_args();run(a.output,a.owned)
