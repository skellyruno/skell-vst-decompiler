"""Independent built-in and original fixture control contrasts; no vendor loading."""
import json
import numpy as np
from scipy.signal import butter, sosfilt
import pedalboard as p
from skell_vst_decompiler.control_interaction import analyze


def stimulus(fs, case):
    t=np.arange(fs*2)/fs
    if case==0:
        env=np.where((t%0.4)<0.2,1.,.15)
        return np.stack([.22*env*np.sin(2*np.pi*197*t),.17*np.sin(2*np.pi*443*t)]).astype(np.float32)
    rng=np.random.default_rng(814)
    return (.18*rng.uniform(-1,1,(2,len(t)))).astype(np.float32)


def render(name, x, fs, a, b):
    if name=='sidechain_original':
        # Known-answer split-band ducking, independent key derived from right channel.
        lo=sosfilt(butter(2,700+1200*a,fs=fs,output='sos'),x,axis=-1)
        key=np.abs(x[1]); env=sosfilt(butter(1,25,fs=fs,output='sos'),key)
        return x-lo+lo/(1+(2+8*b)*env)
    if name=='stereo_original':
        mid=(x[0]+x[1])*.5; side=(x[0]-x[1])*.5*(.4+1.2*a)
        d=int(fs*.002*b); delayed=np.zeros_like(side)
        if d:delayed[d:]=side[:-d]
        else:delayed=side
        return np.stack([mid+delayed,mid-delayed])
    effects={
        'compressor':lambda:[p.Compressor(threshold_db=-18-12*a,ratio=2+4*b,attack_ms=6,release_ms=70)],
        'eq':lambda:[p.PeakFilter(cutoff_frequency_hz=200+400*a,gain_db=2+4*b,q=.8)],
        'color':lambda:[p.PeakFilter(cutoff_frequency_hz=250,gain_db=6*a,q=.8),p.Distortion(drive_db=3+9*b)],
        'clip':lambda:[p.Gain(gain_db=6+6*a),p.Clipping(threshold_db=-12+6*b)],
        'chorus':lambda:[p.Chorus(rate_hz=.5+1.5*a,depth=.15+.35*b,feedback=.15,mix=.6)],
        'delay':lambda:[p.Delay(delay_seconds=.07+.11*a,feedback=.1+.45*b,mix=.65)],
        'reverb':lambda:[p.Reverb(room_size=.2+.55*a,damping=.4,wet_level=.15+.35*b,dry_level=.4)],
        'pitch_plus_gain':lambda:[p.PitchShift(semitones=2+3*a),p.Gain(gain_db=-3+3*b)],
    }
    return p.Pedalboard(effects[name]())(x.copy(),fs,reset=True)


def main():
    rows=[]
    names=('compressor','eq','color','clip','chorus','delay','reverb','pitch_plus_gain','sidechain_original','stereo_original')
    for fs in (44100,48000,96000):
        for case in (0,1):
            x=stimulus(fs,case)
            for name in names:
                obs=np.asarray([[np.stack([render(name,x,fs,a,b).T for _ in range(2)]) for b in (0,1)] for a in (0,1)])
                r=analyze(obs)
                rows.append(dict(family=name,rate=fs,stimulus=case,**r))
    print(json.dumps(dict(scope='independent built-in and original synthetic fixtures; no host latency verification or vendor capture',observations=len(rows)*8,rows=rows),indent=2,allow_nan=False))


if __name__=='__main__':main()
