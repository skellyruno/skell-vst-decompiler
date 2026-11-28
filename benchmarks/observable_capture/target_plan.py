"""Build an exhaustive *measurement plan* from previously verified public identity metadata.
No parameter names guessed; no vendor code or audio processed.
"""
import argparse, json
from pathlib import Path
from observable_audio import valid_sha

GROUPS={
'dynamics':('Custom Opto','FG-116 Modern','FG-116 Vintage','FG-116','FG-2A','FG-401','FG-Bomber','FG-Stress','The Monster','U73b'),
'eq':('AirEQAir','AirEQEarth','CS-EQ','CS-Lift','FG-A','FG-N','FG-S'),
'color':('FG-73','FG-76','Hollywood','London','New York','Revival','VCC Channel','VCC MixBuss','VMC Classic Tubes'),
'gate':('Gate Classic','Gate Drums'),
'rack':('Blackbird Studio','Classic Instruments','Trimmer')}
EXTERNAL={
'Auburn Sounds Panagement 2-64.vst3':('stereo','modulation'),
'Auto-Key.vst3':(), 'DeeDoubler.vst3':('stereo','modulation'), 'MB MixHead.vst3':('color','rack'),
'MixWave DW Fearn VT-5.vst3':('eq','color'), 'SSL Fusion Stereo Image.vst3':('stereo',),
'StandardCLIP.vst3':('clip',), 'Trackspacer25.vst3':(), 'Brauer Motion.dll':('modulation','stereo'),
'Waves StudioRack for OBS.dll':('rack',), 'A1TriggerGate-x64.vst3':('gate','modulation'),
'Gem Dopamine-64.vst3':('color','eq'), 'TVB Rack V2.vst3':('rack','dynamics','eq','color','gate','clip','stereo','pitch','modulation','convolution')}

def build(vmr,audit):
    rows=[];assigned={n:f for f,names in GROUPS.items() for n in names};b=audit['binaries']
    def row(name,sha,fams,kind,status='ready_for_declared_audio_capture',note='Public host control ID and actual normalized readback must be supplied by owner; not derived from serialized field names.'):
        if sha is not None and not valid_sha(sha):raise ValueError('invalid source identity')
        rows.append(dict(target=name,binary_sha256=sha,identity_kind=kind,families=list(fams),capture_status=status,note=note,qualified_commercial_cohorts=0))
    if len(vmr['rows'])!=31 or len(b['external'])!=13 or len(b['legacy'])!=2:raise ValueError('incomplete corpus')
    if set(assigned)!={r['name'][:-4] for r in vmr['rows']} or set(EXTERNAL)!={r['name'] for r in b['external']}:raise ValueError('target coverage mismatch')
    for r in vmr['rows']:
        n=r['name'];f=assigned[n[:-4]];row(n,r['sha256'],(f,), 'processor','ready_for_declared_audio_capture','Isolate the exact module inside the licensed rack; verify module binary hash, public rack slot/control readback and stage identity. Do not equate preset fields with automation IDs.')
    for r in b['external']:
        n=r['name'];f=EXTERNAL[n]
        if n=='Auto-Key.vst3':row(n,r['sha256'],(), 'processor','separate_key_observation_required','No ordinary .text; retain scanner guard. Licensed host key/mode/confidence or observed UI output on labeled notes/chords; audio pass-through is not key-detection evidence.')
        elif n=='Trackspacer25.vst3':row(n,r['sha256'],(), 'processor','separate_sidechain_observation_required','Read-only scope; recreation excluded. Requires separately identified main/key streams and owner-exported licensed host observations.')
        else:row(n,r['sha256'],f,'processor')
    for r in b['legacy']:
        f=('pitch',) if r['name']=='Auto-Tune Evo' else ('modulation',)
        row(r['name'],r['sha256'],f,'processor',note='Use legitimate compatible installed host and public controls; do not execute raw legacy binary in research environment.')
    row('IR1',None,('convolution',),'unidentified_container_component','processor_identity_required','Verify actual licensed host component identity (e.g. class ID, name/version) and container provenance before qualification; WaveShell SHA alone is not IR1 identity.')
    rows[-1]['container_sha256']=b['container']['sha256']
    if len(rows)!=47 or len({r['target'] for r in rows})!=47 or len({r['binary_sha256'] for r in rows if r['binary_sha256']})!=46:raise ValueError('identity collision')
    return dict(schema=1,scope='Proposed primary probe selection, not verified internal effect classification or completed commercial behavior.',targets=rows)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('vmr');p.add_argument('audit');p.add_argument('out');a=p.parse_args();r=build(json.loads(Path(a.vmr).read_text()),json.loads(Path(a.audit).read_text()));Path(a.out).write_text(json.dumps(r,indent=2)+'\n');print(len(r['targets']),'targets')
