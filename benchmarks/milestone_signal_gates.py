"""Independent clipping and mono-compatible widening research; no vendor loading."""
import argparse
import ctypes
import json
import hashlib
from pathlib import Path
import numpy as np
from scipy.signal import resample, resample_poly
import soundfile as sf


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def db(x):
    return float(20*np.log10(max(x, 1e-15)))


def interval_renderer(library):
    lib = ctypes.CDLL(str(Path(library).resolve()))
    fn = lib.interval_render
    vec = np.ctypeslib.ndpointer(dtype=np.float64, ndim=1, flags='C_CONTIGUOUS')
    fn.argtypes = [vec, vec, ctypes.c_uint, ctypes.c_double]
    fn.restype = None
    def render(x, c=.5):
        a = np.ascontiguousarray(x, dtype=np.float64)
        out = np.empty_like(a)
        fn(a, out, len(a), c)
        return out
    def doubler(x, delay, amount):
        a=np.ascontiguousarray(x.ravel(),dtype=np.float64);out=np.empty_like(a)
        fn=lib.doubler_render;fn.argtypes=[vec,vec,ctypes.c_uint,ctypes.c_uint,ctypes.c_double,ctypes.c_double];fn.restype=ctypes.c_int
        if not fn(a,out,len(x),delay,amount,.95):raise ValueError('native doubler preparation failed')
        return out.reshape(-1,2)
    return render,doubler


def tone_metrics(y, k):
    s = np.abs(np.fft.rfft(y))/len(y)
    h = np.arange(k, len(s), k)
    residual = s.copy(); residual[0] = 0; residual[h] = 0
    return db(np.linalg.norm(residual)/max(s[k],1e-15)), db(2*s[k])


def tone_grid(render):
    rows=[]
    for fs in (44100,48000,96000):
        n=4096; t=np.arange(n); reference_factor=32
        for fraction in (.035,.079,.169,.231,.397):
            k=int(round(n*fraction))|1
            for level in (.35,.8,1.4):
                x=level*np.sin(2*np.pi*k*t/n)
                # Prepend previous periodic sample to avoid a reset transient in the FFT.
                cand=render(np.r_[x[-1],x])[1:]; raw=np.clip(x,-.5,.5)
                hi=level*np.sin(2*np.pi*k*np.arange(n*reference_factor)/(n*reference_factor))
                ideal=resample(np.clip(hi,-.5,.5),n)
                hi_half=level*np.sin(2*np.pi*k*(np.arange(n*reference_factor)/reference_factor-.5)/n)
                ideal_half=resample(np.clip(hi_half,-.5,.5),n)
                ra,rf=tone_metrics(raw,k); ca,cf=tone_metrics(cand,k)
                rows.append(dict(rate=fs,frequency_hz=k*fs/n,level=level,raw_alias_db=ra,
                    candidate_alias_db=ca,fundamental_delta_db=cf-rf,
                    raw_error=rms(raw-ideal),candidate_error=rms(cand-ideal_half)))
                for factor in (2,4):
                    u=level*np.sin(2*np.pi*k*np.arange(n*factor)/(n*factor))
                    base=resample(np.clip(u,-.5,.5),n)
                    v=resample(render(np.r_[u[-1],u])[1:],n)
                    h=level*np.sin(2*np.pi*k*(np.arange(n*32)/32-.5/factor)/n)
                    target=resample(np.clip(h,-.5,.5),n)
                    ba,bf=tone_metrics(base,k); va,vf=tone_metrics(v,k)
                    rows[-1][str(factor)]=dict(raw_alias_db=ba,candidate_alias_db=va,
                        fundamental_delta_db=vf-bf,raw_error=rms(base-ideal),candidate_error=rms(v-target))
    return rows


def widen(x, delay, amount):
    if x.ndim!=2 or x.shape[1]!=2 or not 0<delay<len(x) or not 0<=amount<=1:
        raise ValueError('invalid stereo input or delay')
    mid=x.mean(axis=1); delayed=np.zeros_like(mid); delayed[delay:]=mid[:-delay]
    delta=amount*(delayed-mid)
    haas=x.copy(); haas[:,1]+=delta
    balanced=x+np.column_stack((-delta/2,delta/2))
    # For normalized original input, constrain only the new side injection.
    # Preserve original mid and original side when injection is zero.
    side=(x[:,0]-x[:,1])/2; limit=np.maximum(.95,np.max(np.abs(x),axis=1))-np.abs(mid)
    proposed=side-delta/2
    bounded_side=np.clip(proposed,-limit,limit)
    bounded=np.column_stack((mid+bounded_side,mid-bounded_side))
    return haas, balanced, bounded


def stereo_metrics(x,y):
    mid=x.mean(axis=1); new_mid=y.mean(axis=1)
    side=(y[:,0]-y[:,1])/2
    corr=np.corrcoef(y.T)[0,1] if np.std(y[:,0])>0 and np.std(y[:,1])>0 else 0.
    return dict(mono_relative_error=rms(new_mid-mid)/max(rms(mid),1e-15),
        side_rms=rms(side),correlation=float(corr),peak=float(np.max(np.abs(y))))


def recordings(render, doubler, paths):
    rows=[]
    for index,path in enumerate(paths):
        path=Path(path); x,fs=sf.read(path,always_2d=True,dtype='float64')
        if x.shape[1]!=2 or len(x)<fs*4 or not np.isfinite(x).all():
            raise ValueError('expected finite stereo recording at least four seconds')
        start=(len(x)-fs*4)//2; x=x[start:start+fs*4]
        # Same excerpt, matched input level, not level-matched output.
        x=.9*x/max(np.max(np.abs(x)),1e-15)
        source_peak_16x=float(np.max(np.abs(resample_poly(x,16,1,axis=0,window=('kaiser',9.)))))
        for ms in (7,13,21):
            for amount in (.25,.5):
                a,b,c=widen(x,round(fs*ms/1000),amount)
                native=doubler(x,round(fs*ms/1000),amount)
                np.testing.assert_allclose(native,c,rtol=0,atol=2e-15)
                ma,mb=stereo_metrics(x,a),stereo_metrics(x,b)
                rows.append(dict(source_index=index,rate=fs,delay_ms=ms,amount=amount,
                    baseline=ma,candidate=mb,bounded=stereo_metrics(x,native),
                    source_peak_16x=source_peak_16x,
                    estimated_peak_16x=float(np.max(np.abs(resample_poly(native,16,1,axis=0,window=('kaiser',9.))))),
                    native_oracle_max=float(np.max(np.abs(native-c))),side_difference=rms((a[:,0]-a[:,1]-b[:,0]+b[:,1])/2)))
        # Compare clipping with an independent 16x reconstruction estimate.
        # Exclude edge transients; reference is not a certified true-peak measurement.
        for gain in (1.,2.):
            v=x*gain; raw=np.clip(v,-.5,.5); cand=np.column_stack([render(v[:,i]) for i in (0,1)])
            up=resample_poly(v,16,1,axis=0,window=('kaiser',9.))
            wet=np.clip(up,-.5,.5)
            ref=resample_poly(wet,1,16,axis=0,window=('kaiser',9.))
            half=resample_poly(np.roll(wet,8,axis=0),1,16,axis=0,window=('kaiser',9.))
            sl=slice(1024,-1024)
            row=dict(source_index=index,rate=fs,gain=gain,source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                raw_error=rms((raw-ref)[sl]),candidate_error=rms((cand-half)[sl]),
                raw_rms=rms(raw[sl]),candidate_rms=rms(cand[sl]))
            for factor in (2,4):
                u=resample_poly(v,factor,1,axis=0,window=('kaiser',9.))
                base=resample_poly(np.clip(u,-.5,.5),1,factor,axis=0,window=('kaiser',9.))
                cv=np.column_stack([render(u[:,i]) for i in (0,1)])
                cv=resample_poly(cv,1,factor,axis=0,window=('kaiser',9.))
                target=resample_poly(np.roll(wet,8//factor,axis=0),1,16,axis=0,window=('kaiser',9.))
                row[str(factor)]=dict(raw_error=rms((base-ref)[sl]),candidate_error=rms((cv-target)[sl]))
            rows.append(row)
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('library');p.add_argument('recordings',nargs='*');p.add_argument('--output',required=True);a=p.parse_args()
    render,doubler=interval_renderer(a.library);tones=tone_grid(render);audio=recordings(render,doubler,a.recordings)
    result=dict(scope='independent native clipping and offline stereo experiment; no vendor audio or listening approval',tones=tones,recordings=audio)
    Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
