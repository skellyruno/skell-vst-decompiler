"""Load only the owned Skell DSP Research AB fixture in the supported host."""
import argparse,json,ctypes,hashlib,sys
from pathlib import Path
import numpy as np
import pedalboard as pb
import soundfile as sf
from scipy.signal import firwin,resample_poly
from measure_chain import render
MODES=('Dry','Direct 16x','Staged 16x','Sample bounded stereo','Reconstruction stereo')

def main():
    p=argparse.ArgumentParser();p.add_argument('plugin');p.add_argument('library');p.add_argument('output');p.add_argument('recordings',nargs='*');p.add_argument('--module-sha256',required=True);a=p.parse_args();plugin=Path(a.plugin).resolve();assert plugin.name=='Skell DSP Research AB.vst3' and plugin.is_dir();module=plugin/'Contents'/('x86_64-win' if sys.platform=='win32' else 'x86_64-linux')/('Skell DSP Research AB.vst3' if sys.platform=='win32' else 'Skell DSP Research AB.so');assert hashlib.sha256(module.read_bytes()).hexdigest()==a.module_sha256; e=pb.load_plugin(str(module if sys.platform=='win32' else plugin));assert e.name=='Skell DSP Research AB' and set(e.parameters['mode'].valid_values)==set(MODES)
    e.drive=6.;e.width=.5;drive=10**(float(e.drive)/20);run=render(a.library);lib=ctypes.CDLL(str(Path(a.library).resolve()));fn=lib.side_fast;vec=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');fn.argtypes=[vec,vec,vec,vec,ctypes.c_uint];fn.restype=ctypes.c_ulonglong
    h=16*firwin(321,1/16,window=('kaiser',9));ix=160+np.arange(16)[:,None]-16*np.arange(-10,11)[None,:];k=np.ascontiguousarray(np.where((ix>=0)&(ix<len(h)),h[np.clip(ix,0,len(h)-1)],0.));rows=[]
    def oracle(x,fs,mode):
        v=np.ascontiguousarray(x.T,dtype=np.float64)
        if mode=='Dry':return x.copy()
        if mode in MODES[1:3]:return np.column_stack([run(v[:,c]*drive,int(mode==MODES[2]))[0] for c in range(2)]).T
        m=v.mean(axis=1);s=(v[:,0]-v[:,1])/2;d=round(fs*.013);delayed=np.r_[np.zeros(d),m[:-d]];lim=np.maximum(.95,np.max(abs(v),axis=1))-abs(m);side=np.clip(s-.25*(delayed-m),-lim,lim)
        if mode==MODES[3]:return np.column_stack((m+side,m-side)).T
        y=np.empty_like(v);bad=fn(k,v,np.ascontiguousarray(side-s),y,len(v));assert bad==0;return y.T
    def check(x,fs,label):
        for mode in MODES:
            e.mode=mode;ref=oracle(x,fs,mode);outs=[]
            for block in (64,512):
                y=e(x.copy(),fs,buffer_size=block,reset=True);assert y.shape==x.shape and np.isfinite(y).all();assert e.reported_latency_samples==65
                err=float(np.max(abs(y-ref)));assert err<2e-6,(label,mode,block,err);outs.append(y);rows.append(dict(label=label,rate=fs,mode=mode,block=block,reported_latency=e.reported_latency_samples,max_oracle_error=err,peak=float(np.max(abs(y)))))
            assert np.array_equal(outs[0],outs[1]),(label,mode,float(np.max(abs(outs[0]-outs[1]))))
    for fs in (44100,48000,96000,192000):
        n=8192;t=np.arange(n)/fs;x=np.stack((.12*np.sin(2*np.pi*221*t),.09*np.sin(2*np.pi*931*t))).astype(np.float32);x[:,128]+=.1;check(x,fs,'synthetic')
    for i,path in enumerate(a.recordings):
        v,fs=sf.read(path,always_2d=True,dtype='float64');v=v[(len(v)-fs*2)//2:][:fs*2];x=np.ascontiguousarray((v*.7/max(np.max(abs(v)),1e-15)).T,dtype=np.float32);check(x,fs,f'recording_{i}')
    Path(a.output).write_text(json.dumps(dict(scope='owned VST3 Pedalboard supported-host render; not FL Studio',renders=len(rows),max_error=max(r['max_oracle_error'] for r in rows),rows=rows),indent=2)+'\n');print(len(rows),'actual VST3 renders; max oracle error',max(r['max_oracle_error'] for r in rows))
if __name__=='__main__':main()
