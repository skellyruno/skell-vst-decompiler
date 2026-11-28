"""Paired native stage and quiet-window parity on the recording excerpts."""
import argparse, ctypes, json, time
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from measure import interp, native


def main():
    p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('candidate');p.add_argument('output');p.add_argument('recordings',nargs='+');a=p.parse_args()
    old=native(a.baseline);new=native(a.candidate);dll=ctypes.CDLL(str(Path(a.candidate).resolve()));f=dll.clip_render
    vec=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');f.argtypes=[vec,vec,ctypes.c_uint];f.restype=None
    rows=[];clips=[]
    for i,path in enumerate(a.recordings):
        x,fs=sf.read(path,always_2d=True,dtype='float64');x=x[(len(x)-4*fs)//2:][:4*fs];x=x*.9/max(np.max(abs(x)),1e-15)
        for gain in (1.,2.):
            u=resample_poly(x*gain,4,1,axis=0,window=('kaiser',9));ref=np.clip(interp(u),-.5,.5);y=np.empty_like(ref)
            for c in range(2):
                v=np.ascontiguousarray(u[:,c]);w=np.empty(len(v)*4);f(v,w,len(v));y[:,c]=w
            err=float(np.max(abs(y-ref)));assert err<2e-15;clips.append(dict(index=i,gain=gain,frames=len(y),max_error=err))
        mid=x.mean(axis=1);s=(x[:,0]-x[:,1])/2
        for ms in (7,13,21):
            d=round(fs*ms/1000);delayed=np.r_[np.zeros(d),mid[:-d]]
            for amount in (.25,.5):
                lim=np.maximum(.95,np.max(abs(x),axis=1))-abs(mid);delta=np.clip(s-.5*amount*(delayed-mid),-lim,lim)-s
                times=[];err=0.
                for repeat in range(3):
                    if repeat%2:y,b,t=old(x,delta);z,c,u=new(x,delta)
                    else:z,c,u=new(x,delta);y,b,t=old(x,delta)
                    err=max(err,float(np.max(abs(y-z))));assert b==c and err<2e-14;times.append([t,u])
                rows.append(dict(index=i,delay_ms=ms,amount=amount,max_error=err,times=times));print(i,ms,amount,err,flush=True)
    Path(a.output).write_text(json.dumps(dict(clip=clips,side=rows),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
