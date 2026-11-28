"""Build private aligned, RMS-matched A/B WAVs and anonymous labels."""
import ctypes,json,hashlib,random,sys
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly,firwin
from measure_chain import render,rms

def main():
    root=Path(sys.argv[1]);root.mkdir(exist_ok=False);(root/'audio').mkdir();lib=ctypes.CDLL(str(Path(sys.argv[2]).resolve()));fn=lib.side_fast
    vec=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');fn.argtypes=[vec,vec,vec,vec,ctypes.c_uint];fn.restype=ctypes.c_ulonglong
    run=render(sys.argv[2]);h=16*firwin(321,1/16,window=('kaiser',9));ix=160+np.arange(16)[:,None]-16*np.arange(-10,11)[None,:];k=np.ascontiguousarray(np.where((ix>=0)&(ix<len(h)),h[np.clip(ix,0,len(h)-1)],0.));rng=random.Random(98317);rows=[];keys={}
    for i,p in enumerate(sys.argv[3:]):
        x,fs=sf.read(p,always_2d=True,dtype='float64');x=x[(len(x)-4*fs)//2:][:4*fs];x=np.ascontiguousarray(x*.9/max(np.max(abs(x)),1e-15));mid=x.mean(axis=1);side=(x[:,0]-x[:,1])/2
        direct=np.column_stack([run(x[:,c]*2,0)[0] for c in range(2)]);staged=np.column_stack([run(x[:,c]*2,1)[0] for c in range(2)])
        d=round(fs*.013);delayed=np.r_[np.zeros(d),mid[:-d]];lim=np.maximum(.95,np.max(abs(x),axis=1))-abs(mid);old=np.clip(side-.25*(delayed-mid),-lim,lim);oldwet=np.column_stack((mid+old,mid-old));delta=np.ascontiguousarray(old-side);y=np.empty_like(x);bad=fn(k,x,delta,y,len(x));assert bad==0 and np.max(abs(y.mean(axis=1)-mid))<1e-14
        for kind,a,b in [('Clip',direct,staged),('Stereo',oldwet,y)]:
            # independently match both to quieter RMS, then common attenuation for headroom.
            level=min(rms(a),rms(b));a=a*(level/max(rms(a),1e-15));b=b*(level/max(rms(b),1e-15));gain=min(1.,.85/max(np.max(abs(a)),np.max(abs(b)),1e-15));a*=gain;b*=gain
            # match levels before export; no shifts, common 10 ms edge fades for click-free loop.
            fade=np.linspace(0,1,round(fs*.01));a[:len(fade)]*=fade[:,None];a[-len(fade):]*=fade[::-1,None];b[:len(fade)]*=fade[:,None];b[-len(fade):]*=fade[::-1,None]
            name=f'{kind.lower()}_{i+1:02d}';rev=rng.choice([False,True]);keys[name]={'A':'candidate' if rev else 'baseline','B':'baseline' if rev else 'candidate'};a,b=(b,a) if rev else (a,b)
            files=[]
            for label,v in [('A',a),('B',b)]:
                rel=f'audio/{name}_{label}.wav';sf.write(root/rel,v,fs,subtype='FLOAT');z,r=sf.read(root/rel,always_2d=True,dtype='float64');assert r==fs and z.shape==x.shape and np.isfinite(z).all();files.append(dict(file=rel,sha256=hashlib.sha256((root/rel).read_bytes()).hexdigest(),rms=rms(z)))
            rows.append(dict(id=name,title=f'{kind} / recording {i+1}',rate=fs,frames=len(x),files=files))
    (root/'manifest.json').write_text(json.dumps(rows,indent=2));(root/'answer_key.json').write_text(json.dumps(keys,indent=2));print(len(rows),'A/B pairs')
if __name__=='__main__':main()
