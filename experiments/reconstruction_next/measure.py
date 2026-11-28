"""Independent offline clip and native side budget; no vendor loading."""
import argparse, ctypes, hashlib, json, time
from pathlib import Path
import numpy as np
from scipy.signal import resample, resample_poly, firwin, correlate
from scipy.ndimage import minimum_filter1d
import soundfile as sf


def interp(x, factor=4, points=8, periodic=False):
    offsets=np.arange(-points//2+1,points//2+1);n=len(x);y=np.empty((n*factor,)+x.shape[1:]);y[::factor]=x
    for phase in range(1,factor):
        t=phase/factor; weights=np.array([np.prod((t-np.delete(offsets,j))/(o-np.delete(offsets,j))) for j,o in enumerate(offsets)])
        if periodic: y[phase::factor]=sum(w*np.roll(x,-int(o),axis=0) for w,o in zip(weights,offsets))
        else:
            a=np.pad(x,[(points//2,points//2)]+[(0,0)]*(x.ndim-1));y[phase::factor]=sum(w*a[points//2+o:points//2+o+n] for w,o in zip(weights,offsets))
    return y


def kernels():
    h=16*firwin(321,1/16,window=('kaiser',9));idx=160+np.arange(16)[:,None]-16*np.arange(-10,11)[None,:];return np.where((idx>=0)&(idx<len(h)),h[np.clip(idx,0,len(h)-1)],0.)


def budget(x,delta,ceiling=.99):
    cap=np.ones(len(x)+20);x=np.pad(x,((10,10),(0,0)));delta=np.pad(delta,(10,10));pos=np.maximum(delta,0);neg=np.maximum(-delta,0);bad=0
    for h in kernels():
        l=correlate(x[:,0],h,mode='same',method='direct');r=correlate(x[:,1],h,mode='same',method='direct')
        p=correlate(pos,np.maximum(h,0),mode='same',method='direct')+correlate(neg,np.maximum(-h,0),mode='same',method='direct')
        n=correlate(neg,np.maximum(h,0),mode='same',method='direct')+correlate(pos,np.maximum(-h,0),mode='same',method='direct')
        bad+=np.count_nonzero(np.maximum(abs(l),abs(r))>ceiling)
        a=np.maximum(0,np.minimum(ceiling-l,ceiling+r));b=np.maximum(0,np.minimum(ceiling+l,ceiling-r))
        local=np.minimum(np.divide(a,p,out=np.ones_like(a),where=p>0),np.divide(b,n,out=np.ones_like(b),where=n>0))
        cap=np.minimum(cap,np.where(np.maximum(abs(l),abs(r))>ceiling,0,local))
    g=minimum_filter1d(cap,size=21,mode='constant',cval=1)[10:-10];return g,int(bad)


def rms(x):return float(np.sqrt(np.mean(x*x)))
def db(x):return float(20*np.log10(max(x,1e-15)))
def tone(y,k):
    s=np.abs(np.fft.rfft(y));res=s.copy();res[::k]=0;return db(np.linalg.norm(res)/s[k]),db(2*s[k]/len(y))


def tones():
    rows=[];n=4096
    for frac in (.035,.079,.169,.231,.397,.485,.107,.333):
        k=round(n*frac)|1
        for lev in (.35,.8,1.4):
            u=lev*np.sin(2*np.pi*k*np.arange(n*4)/(n*4));direct=resample(np.clip(u,-.5,.5),n)
            ref=resample(np.clip(lev*np.sin(2*np.pi*k*np.arange(n*64)/(n*64)),-.5,.5),n)
            cand=resample(np.clip(interp(u,periodic=True),-.5,.5),n)
            true16=resample(np.clip(lev*np.sin(2*np.pi*k*np.arange(n*16)/(n*16)),-.5,.5),n)
            da,df=tone(direct,k);ca,cf=tone(cand,k);ra,rf=tone(ref,k)
            rows.append(dict(fraction=frac,level=lev,alias_delta=ca-da,fundamental_error=cf-rf,base_fundamental_error=df-rf,baseline_error=rms(direct-ref),candidate_error=rms(cand-ref),direct16_error=rms(true16-ref)))
    return rows


def native(libpath):
    lib=ctypes.CDLL(str(Path(libpath).resolve()));f=lib.side_render
    vec=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');f.argtypes=[vec,vec,vec,vec,ctypes.c_uint];f.restype=ctypes.c_ulonglong
    k=np.ascontiguousarray(kernels())
    def render(x,d):
        x=np.ascontiguousarray(x);d=np.ascontiguousarray(d);y=np.empty_like(x);start=time.perf_counter();bad=f(k,x,d,y,len(x));return y,int(bad),time.perf_counter()-start
    return render


def peak(x,fac):return float(np.max(abs(resample_poly(x,fac,1,axis=0,window=('kaiser',9)))))


def recordings(paths,render):
    clip=[];side=[];sources=[]
    for i,p in enumerate(paths):
        p=Path(p);x,fs=sf.read(p,always_2d=True,dtype='float64');assert x.shape[1]==2 and len(x)>=4*fs and np.isfinite(x).all()
        x=x[(len(x)-4*fs)//2:][:4*fs];x=np.ascontiguousarray(x*.9/max(np.max(abs(x)),1e-15));mid=x.mean(axis=1);s=(x[:,0]-x[:,1])/2
        sources.append(dict(index=i,rate=fs,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),frames=len(x),source_peak16=peak(x,16),source_peak32=peak(x,32)))
        for gain in (1.,2.):
            v=x*gain;u=resample_poly(v,4,1,axis=0,window=('kaiser',9));sl=slice(1024,-1024)
            start=time.perf_counter();d=resample_poly(np.clip(u,-.5,.5),1,4,axis=0,window=('kaiser',9));base_time=time.perf_counter()-start
            start=time.perf_counter();e=resample_poly(np.clip(interp(u),-.5,.5),1,16,axis=0,window=('kaiser',9));cand_time=time.perf_counter()-start
            direct16=resample_poly(np.clip(resample_poly(v,16,1,axis=0,window=('kaiser',9)),-.5,.5),1,16,axis=0,window=('kaiser',9))
            ref=resample_poly(np.clip(resample_poly(v,64,1,axis=0,window=('kaiser',9)),-.5,.5),1,64,axis=0,window=('kaiser',9))
            clip.append(dict(index=i,gain=gain,base_error=rms((d-ref)[sl]),candidate_error=rms((e-ref)[sl]),direct16_error=rms((direct16-ref)[sl]),base_time=base_time,candidate_time=cand_time))
        for ms in (7,13,21):
            delay=round(fs*ms/1000);delayed=np.r_[np.zeros(delay),mid[:-delay]]
            for a in (.25,.5):
                lim=np.maximum(.95,np.max(abs(x),axis=1))-abs(mid);old=np.clip(s-.5*a*(delayed-mid),-lim,lim);delta=old-s
                g,bad=budget(x,delta);y=x+np.column_stack((g*delta,-g*delta));z,nbad,elapsed=render(x,delta)
                previous=np.column_stack((mid+old,mid-old));err=float(np.max(abs(y-z)));assert err<2e-14
                side.append(dict(index=i,delay_ms=ms,amount=a,baseline_violations=bad,native_violations=nbad,oracle_error=err,mono_error=float(np.max(abs(z.mean(axis=1)-mid))),old_peak16=peak(previous,16),new_peak16=peak(z,16),new_peak32=peak(z,32),side_rms_delta_db=db(rms((z[:,0]-z[:,1])/2)/max(rms(old),1e-15)),mean_gain=float(g.mean()),native_seconds=elapsed))
                print('source',i,ms,a,'peak32',side[-1]['new_peak32'],'native sec',elapsed,flush=True)
    return sources,clip,side


def main():
    p=argparse.ArgumentParser();p.add_argument('library');p.add_argument('output');p.add_argument('recordings',nargs='*');a=p.parse_args();rows=tones();sources,clip,side=recordings(a.recordings,native(a.library));Path(a.output).write_text(json.dumps(dict(scope='independent offline clip and native finite-kernel side budget; no vendor capture or host validation',tones=rows,sources=sources,clip=clip,side=side),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
