import argparse,ctypes,json,time,hashlib
from pathlib import Path
import numpy as np
from scipy.signal import firwin,upfirdn,resample
import soundfile as sf

def prototype():
    h=firwin(1025,1/16,window=('kaiser',9.));return np.ascontiguousarray((h+h[::-1])*.5)
def render(lib):
    dll=ctypes.CDLL(str(Path(lib).resolve()));f=dll.causal_clip;arr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');f.argtypes=[arr,arr,arr,ctypes.c_uint,ctypes.c_int,ctypes.c_double];f.restype=ctypes.c_int
    h=prototype()
    def run(x,mode,ceiling=.5):
        x=np.ascontiguousarray(x,dtype=np.float64);y=np.empty_like(x);t=time.perf_counter();assert f(h,x,y,len(x),mode,ceiling);return y,time.perf_counter()-t
    return run

def rms(x):return float(np.sqrt(np.mean(x*x)))
def db(x):return float(20*np.log10(max(x,1e-15)))
def tone(y,k):
    s=np.abs(np.fft.rfft(y));r=s.copy();r[::k]=0;return db(np.linalg.norm(r)/max(s[k],1e-15)),db(2*s[k]/len(y))
def main():
    p=argparse.ArgumentParser();p.add_argument('library');p.add_argument('output');p.add_argument('recordings',nargs='*');a=p.parse_args();run=render(a.library);h=prototype();rng=np.random.default_rng(541);x=rng.uniform(-.8,.8,8192)
    direct,_=run(x,0);ref=upfirdn(h,np.clip(upfirdn(16*h,x,up=16),-.5,.5),down=16)[64:64+len(x)];oracle=float(np.max(abs(ref-direct)));assert oracle<1e-13
    rows=[];n=4096;pad=128
    for frac in (.035,.079,.169,.231,.397,.485,.107,.333):
        k=round(n*frac)|1
        for lev in (.35,.8,1.4):
            x=lev*np.sin(2*np.pi*k*np.arange(-pad,n+pad)/n);d,_=run(x,0);s,_=run(x,1);d=d[pad:pad+n];s=s[pad:pad+n]
            up=lev*np.sin(2*np.pi*k*np.arange(n*64)/(n*64));ideal=resample(np.clip(up,-.5,.5),n)
            da,df=tone(d,k);sa,sf_=tone(s,k);_,rf=tone(ideal,k)
            rows.append(dict(frac=frac,level=lev,alias_delta=sa-da,fund_delta=sf_-df,direct_fund_error=df-rf,staged_fund_error=sf_-rf,relative_difference=rms(s-d)/max(rms(d),1e-15)))
    rec=[]
    for i,path in enumerate(a.recordings):
        x,fs=sf.read(path,always_2d=True,dtype='float64');x=x[(len(x)-fs*4)//2:][:fs*4];x=.9*x/max(np.max(abs(x)),1e-15)
        for gain in (1.,2.):
            times=[];d=s=None
            for repeat in range(3):
                pair={}
                for mode in (repeat%2,1-repeat%2):
                    chans=[run(x[:,c]*gain,mode) for c in range(2)];pair[mode]=(np.column_stack([v[0] for v in chans]),sum(v[1] for v in chans))
                d,t=pair[0];s,u=pair[1];times.append([t,u])
            sl=slice(128,-128);rec.append(dict(index=i,gain=gain,rate=fs,source_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),times=times,relative_difference=rms((s-d)[sl])/max(rms(d[sl]),1e-15),rms_delta_db=db(rms(s[sl])/rms(d[sl])),peak_direct=float(np.max(abs(d))),peak_staged=float(np.max(abs(s)))))
            print('recording',i,gain,'ratio',np.median([u/t for t,u in times]),'error',rec[-1]['relative_difference'],flush=True)
    Path(a.output).write_text(json.dumps(dict(direct_oracle_max=oracle,tones=rows,recordings=rec),indent=2)+'\n')
if __name__=='__main__':main()
