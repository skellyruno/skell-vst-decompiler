"""Causal known-pole correction validation. Not actual vocal-formant extraction."""
import argparse,ctypes,json,hashlib
from pathlib import Path
import numpy as np
from scipy.signal import lfilter,resample_poly
import soundfile as sf

def shaped(x,fs,model):
    for f,b in model:
        r=np.exp(-np.pi*b/fs);a=[1.,-2*r*np.cos(2*np.pi*f/fs),r*r];x=lfilter([sum(a)],a,x)
    return x

def rms(x):return float(np.sqrt(np.mean(x*x)))
def main():
    p=argparse.ArgumentParser();p.add_argument('lib');p.add_argument('out');p.add_argument('recordings',nargs='*');a=p.parse_args();lib=ctypes.CDLL(str(Path(a.lib).resolve()));f=lib.match_formant;vec=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');f.argtypes=[ctypes.c_double,vec,vec,vec,vec,ctypes.c_uint];f.restype=ctypes.c_int
    models=[[(350,90),(2200,130),(2900,190)],[(700,120),(1200,160),(2650,230)],[(450,100),(1000,150),(2450,220)]];rows=[];rng=np.random.default_rng(47)
    def case(x,fs,m,semitones,label):
        target=np.ascontiguousarray(m,dtype=np.float64);shift=np.ascontiguousarray(target*2**(semitones/12));ref=shaped(x,fs,target);before=shaped(x,fs,shift)
        # Identical gain scaling for excitation, both references and candidate. No output normalization.
        scale=min(1.,.5/max(np.max(abs(ref)),np.max(abs(before)),1e-15));ref*=scale;before=np.ascontiguousarray(before*scale);out=np.empty_like(before);assert f(fs,shift,target,before,out,len(out));base=rms(before-ref)/max(rms(ref),1e-15);err=rms(out-ref)/max(rms(ref),1e-15);assert err<1e-8 and np.isfinite(out).all();rows.append(dict(label=label,rate=fs,shift=semitones,before_error=base,after_error=err,peak=float(np.max(abs(out)))))
    for fs in (44100,48000,96000,192000):
        t=np.arange(fs)/fs;phase=2*np.pi*(117*t+11*t*t);x=.00005*sum(np.sin(n*phase+.2*n)/n for n in range(1,51))+.000001*rng.standard_normal(fs)
        for j,m in enumerate(models):
            for semitones in (-5,3,7):case(x,fs,m,semitones,f'voiced_fixture_{j}')
    for i,path in enumerate(a.recordings):
        x,fs=sf.read(path,always_2d=True,dtype='float64');x=x[(len(x)-fs*2)//2:][:2*fs].mean(axis=1)*.0001
        for j in (-5,7):case(x,fs,models[i%len(models)],j,f'recorded_excitation_{i}')
    Path(a.out).write_text(json.dumps(dict(scope='known artificial resonators; not actual formant estimation, pitch shifting or vocal-formant preservation validation',cases=rows),indent=2)+'\n')
    print('cases',len(rows),'worst after',max(r['after_error'] for r in rows),'median before',np.median([r['before_error'] for r in rows]))
if __name__=='__main__':main()
